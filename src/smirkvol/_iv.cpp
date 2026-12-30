// Black-76 implied volatility in C++ (the extension module smirkvol._iv).
//
// Safeguarded Newton in log-volatility: each Newton step is taken only if it stays inside
// the current bracket [a, b] for ln(sigma), otherwise the step bisects. The bracket shrinks
// every iteration, so the method cannot diverge, and near the root it converges
// quadratically: a handful of iterations instead of the 64 halvings the NumPy solver
// (smirkvol.black.implied_vol_py) uses. For out-of-the-money quotes, the ones the surface is
// built from, both find the same root to about 1e-13 in vol.

#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>

#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>

namespace py = pybind11;

namespace {

inline double norm_cdf(double x) { return 0.5 * std::erfc(-x / std::sqrt(2.0)); }

constexpr double INV_SQRT_2PI = 0.398942280401432677939946059934;

double solve_one(double price, double F, double K, double T, bool is_call, double D,
                 double lo, double hi, int max_iters) {
    const double nan = std::numeric_limits<double>::quiet_NaN();
    const double u = price / D;                       // undiscounted price
    const double intrinsic = is_call ? std::max(F - K, 0.0) : std::max(K - F, 0.0);
    const double upper = is_call ? F : K;
    if (!(u > intrinsic + 1e-12) || !(u < upper) || !(T > 0.0)) return nan;

    // Solve on the out-of-the-money side: an in-the-money price is intrinsic value plus a small
    // time value, so its vol is better determined from the matching out-of-the-money option,
    // which put-call parity on the forward gives exactly (C - P = F - K, undiscounted).
    double v = u;
    if (intrinsic > 0.0) { v = u - intrinsic; is_call = !is_call; }

    const double lfk = std::log(F / K), sqrt_t = std::sqrt(T);
    double a = std::log(lo), b = std::log(hi);
    double x = 0.5 * (a + b);
    for (int i = 0; i < max_iters && b - a > 1e-15; ++i) {
        const double sigma = std::exp(x), sd = sigma * sqrt_t;
        const double d1 = (lfk + 0.5 * sd * sd) / sd, d2 = d1 - sd;
        const double p = is_call ? F * norm_cdf(d1) - K * norm_cdf(d2)
                                 : K * norm_cdf(-d2) - F * norm_cdf(-d1);
        const double diff = p - v;
        if (diff > 0) b = x; else a = x;              // price rises with vol: keep the root bracketed
        const double vega_x = F * INV_SQRT_2PI * std::exp(-0.5 * d1 * d1) * sd;   // dP / d ln(sigma)
        double next = vega_x > 0 ? x - diff / vega_x : a - 1.0;
        if (!(next > a && next < b)) next = 0.5 * (a + b);                         // bisect instead
        if (std::fabs(next - x) < 1e-15) { x = next; break; }
        x = next;
    }
    const double iv = std::exp(x);
    return iv < hi * 0.999 ? iv : nan;
}

using darr = py::array_t<double, py::array::c_style | py::array::forcecast>;
using barr = py::array_t<bool, py::array::c_style | py::array::forcecast>;

py::array_t<double> implied_vol(darr price, darr F, darr K, darr T, barr is_call, darr D,
                                double lo, double hi, int max_iters) {
    const py::ssize_t n = price.size();
    for (const py::ssize_t m : {F.size(), K.size(), T.size(), is_call.size(), D.size()})
        if (m != n) throw std::invalid_argument("all inputs must have the same length");
    py::array_t<double> out(n);
    const double *p = price.data(), *f = F.data(), *k = K.data(), *t = T.data(), *d = D.data();
    const bool *c = is_call.data();
    double *o = out.mutable_data();
    {
        py::gil_scoped_release release;
        for (py::ssize_t i = 0; i < n; ++i) o[i] = solve_one(p[i], f[i], k[i], t[i], c[i], d[i], lo, hi, max_iters);
    }
    return out;
}

}  // namespace

PYBIND11_MODULE(_iv, m) {
    m.doc() = "Black-76 implied volatility solver (C++).";
    m.def("implied_vol", &implied_vol, py::arg("price"), py::arg("F"), py::arg("K"), py::arg("T"),
          py::arg("is_call"), py::arg("D"), py::arg("lo"), py::arg("hi"), py::arg("max_iters"),
          "Implied vols for flat arrays of equal length; NaN outside the no-arbitrage bounds.");
}

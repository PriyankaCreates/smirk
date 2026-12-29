"""smirkvol: implied volatility surfaces for NSE index options from NSE's own end-of-day files.

The main entry points:

* :func:`fetch_bhavcopy`, :func:`fetch_range` download and tidy NSE F&O bhavcopies
* :func:`implied_vol`, :func:`black76` price and invert Black-76
* :func:`implied_forward` forwards from put-call parity
* :func:`fit_svi`, :func:`fit_ssvi` smile and surface fits with arbitrage checks
* :func:`model_free_variance` the VIX-style variance of one expiry
* :func:`build_day` the whole pipeline for one trading day of one underlying
"""
from .black import black76, black76_delta, implied_vol
from .forward import implied_forward, parity_pairs
from .nse import bhavcopy_url, fetch_bhavcopy, fetch_range, parse_bhavcopy
from .ssvi import fit_ssvi, ssvi_w
from .surface import build_day
from .svi import butterfly_violation, calendar_violation, fit_svi, svi_w
from .vix import interpolate_30d, model_free_variance

__version__ = "0.1.0"

__all__ = [
    "black76", "black76_delta", "implied_vol", "implied_forward", "parity_pairs",
    "bhavcopy_url", "fetch_bhavcopy", "fetch_range", "parse_bhavcopy",
    "fit_ssvi", "ssvi_w", "build_day", "fit_svi", "svi_w", "butterfly_violation", "calendar_violation",
    "model_free_variance", "interpolate_30d", "__version__",
]

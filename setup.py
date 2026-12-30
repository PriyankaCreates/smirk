"""Builds the optional C++ implied-volatility solver (smirkvol._iv).

Everything else is configured in pyproject.toml. The extension is optional: if there is no
C++ compiler the build continues and smirkvol uses its NumPy solver. Set SMIRKVOL_PURE=1 to
skip the extension, which is how the pure-Python wheel on PyPI is built.
"""
import os

from setuptools import setup

ext_modules = []
if not os.environ.get("SMIRKVOL_PURE"):
    try:
        from pybind11.setup_helpers import Pybind11Extension
    except ImportError:
        pass
    else:
        ext_modules = [Pybind11Extension("smirkvol._iv", ["src/smirkvol/_iv.cpp"], cxx_std=17, optional=True)]

setup(ext_modules=ext_modules)

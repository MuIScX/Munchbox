"""Bayesian demand forecasting.

`bayes_model` pulls in PyMC/PyTensor, which is slow to import and memory hungry,
so it is loaded lazily on the first forecast instead of at API start-up.
"""


def run_forecast_job(*args, **kwargs):
    from app.forecasting.bayes_model import run_forecast_job as _run

    return _run(*args, **kwargs)


__all__ = ["run_forecast_job"]

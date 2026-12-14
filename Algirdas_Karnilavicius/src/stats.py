"""Statistics functions"""
import numpy as np
import scipy.stats
import scipy.optimize

def chi2_vs_flat(counts):
    #Chi-squared test of the counts against 'every bin equal'. Returns chi2, ndf, p-value.
    observed = counts.values
    expected = np.full(len(observed), observed.mean())   # same number in every bin
    chi2 = np.sum((observed - expected) ** 2 / expected)
    ndf = len(observed) - 1                              # degrees of freedom
    p_value = scipy.stats.chi2.sf(chi2, ndf)             # chance of a chi2 this big if all equal
    return chi2, ndf, p_value


def gaussian(x, height, centre, width):
    """Gaussian bell curve."""
    return height * np.exp(-(x - centre) ** 2 / (2 * width ** 2))

def parabola(x, height, centre, curvature):
    """Upside-down parabola with its top at x = centre."""
    return height - curvature * (x - centre) ** 2

def fit(function, x, y, y_errors, start):
    """Least-squares fit. Returns best parameters, their errors, chi2 and ndf."""
    params, covariance = scipy.optimize.curve_fit(function, x, y, p0=start,
                                                  sigma=y_errors, absolute_sigma=True)
    errors = np.sqrt(np.diag(covariance))
    chi2 = np.sum(((y - function(x, *params)) / y_errors) ** 2)
    ndf = len(x) - len(params)
    return params, errors, chi2, ndf

def yearly_cycle(month, mean, amplitude, peak):
    """Cosine with a 12-month period: highest at month = peak."""
    return mean + amplitude * np.cos(2 * np.pi * (month - peak) / 12)

def share_with_error(hits, total):
    """Fraction hits/total with its standard error sqrt(p(1-p)/n)."""
    share = hits / total
    error = np.sqrt(share * (1 - share) / total)
    return share, error

def straight_line(x, value_2019, slope):
    """Straight line through the 2019 value, changing by slope each year."""
    return value_2019 + slope * (x - 2019)
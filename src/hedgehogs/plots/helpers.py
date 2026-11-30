"""Explicit adjustments to existing Matplotlib figures and axes."""

from typing import Any, Literal

import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.ticker import AutoMinorLocator


def _to_axes_list(ax):
    if ax is None:
        return [plt.gca()]
    if hasattr(ax, "ravel") and callable(ax.ravel):
        return ax.ravel().tolist()
    if hasattr(ax, "__iter__") and not hasattr(ax, "plot"):
        return list(ax)
    return [ax]


def square(enabled: bool = True, *, ax: Any = None) -> None:
    """Fit a square plotting box inside the axes' allocated layout space.

    Select all non-colour-bar axes in the current figure by default,
    or pass axes/a grid through ax.
    False releases the box constraint. Native data-aspect settings remain.
    """
    if not isinstance(enabled, bool):
        raise TypeError('enabled must be True or False.')
    selected = (plt.gcf().axes if plt.get_fignums() else []) if ax is None else _to_axes_list(ax)
    for axes in selected:
        if hasattr(axes, '_colorbar'):
            continue
        axes.set_box_aspect(1 if enabled else None)


def grid(*, ax: Axes | None = None, axis: Literal["x", "y", "both"] = "both") -> None:
    """Add a dotted major grid beneath the data on the selected axes."""
    if ax is None:
        ax = plt.gca()
    ax.grid(True, which="major", axis=axis,
            linestyle=":", color="black", alpha=0.7)
    ax.set_axisbelow(True)


def minor_ticks(*, ax: Axes | None = None, axis: Literal["x", "y", "both"] = "both") -> None:
    """Add automatic minor ticks to the selected linear axes."""
    if axis not in ("x", "y", "both"):
        raise ValueError("axis must be 'x', 'y', or 'both'.")
    if ax is None:
        ax = plt.gca()
    names: tuple[Literal["x", "y"], ...] = ("x", "y") if axis == "both" else (axis,)
    for name in names:
        coordinate = ax.xaxis if name == "x" else ax.yaxis
        if coordinate.get_scale() != "linear":
            continue
        coordinate.set_minor_locator(AutoMinorLocator())
        major_tick = coordinate.get_major_ticks(numticks=1)[0].tick1line
        ax.tick_params(axis=name, which="minor", direction="out",
                       length=major_tick.get_markersize() * 0.5,
                       width=major_tick.get_markeredgewidth() * 0.6,
                       top=True, right=True)


__all__ = ["grid", "minor_ticks", "square"]


def __dir__() -> list[str]:
    """List the supported figure helpers."""
    return sorted(__all__)

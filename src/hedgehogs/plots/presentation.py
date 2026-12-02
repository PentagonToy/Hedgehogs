"""Finish complete figures before display or export.

Use Matplotlib's renderer for measurement and a bounded candidate search for
legend placement. Keep scientific coordinates unchanged.
"""

from itertools import combinations
from contextlib import contextmanager
from hashlib import blake2b
from typing import Any
import warnings

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.container import BarContainer
from matplotlib.axes import Axes
from matplotlib.collections import LineCollection, QuadMesh
from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties
from matplotlib.text import Annotation, Text
from matplotlib.ticker import FixedLocator, ScalarFormatter
from matplotlib.transforms import Bbox


def _area(box: Any) -> float:
    return max(0., box.width) * max(0., box.height)


def _overlap(first: Any, second: Any) -> float:
    intersection = Bbox.intersection(first, second)
    return 0. if intersection is None else _area(intersection)


def _visible_texts(fig: Any, renderer: Any, excluded: set[Any]) -> list[Any]:
    ordered = fig.findobj(match=Text)
    texts = set(ordered) - excluded
    for ax in fig.findobj(match=Axes):
        if not ax.get_visible():
            texts.difference_update(ax.findobj(match=Text))
            continue
        for axis in (ax.xaxis, ax.yaxis):
            active = set(axis._update_ticks()) if ax.axison else set()
            for tick in (*axis.majorTicks, *axis.minorTicks):
                if tick not in active:
                    texts.discard(tick.label1)
                    texts.discard(tick.label2)
            if not ax.axison:
                texts.discard(axis.label)
    return [text.get_window_extent(renderer) for text in ordered
            if text in texts and text.get_visible() and text.get_text()]


def _legend_location(legend: Any, location: Any) -> None:
    setter = getattr(legend, 'set_loc', None)
    if setter is None:
        setter = legend._set_loc
    setter(location)


def _data_overlap(ax: Any, box: Any, renderer: Any, offsets: dict | None = None) -> float:
    score = sum(_overlap(box, patch.get_window_extent(renderer))
                for patch in ax.patches if patch.get_visible())
    score += sum(_overlap(box, image.get_window_extent(renderer))
                 for image in ax.images if image.get_visible())
    for line in ax.lines:
        if line.get_visible() and line.get_path().transformed(line.get_transform()).intersects_bbox(box, filled=False):
            score += _area(box) * .1
    for collection in ax.collections:
        if not collection.get_visible() or not hasattr(collection, 'get_offsets'):
            continue
        if isinstance(collection, LineCollection):
            score += sum(path.transformed(collection.get_transform()).intersects_bbox(box, filled=False)
                         for path in collection.get_paths()) * _area(box) * .1
            continue
        if isinstance(collection, QuadMesh):
            mesh = ax.transData.transform_bbox(collection.get_datalim(ax.transData))
            score += _overlap(box, mesh)
            continue
        points = (offsets[collection] if offsets is not None else
                  collection.get_offset_transform().transform(collection.get_offsets()))
        points = np.ma.filled(points, np.nan)
        inside = ((points[:, 0] >= box.xmin) & (points[:, 0] <= box.xmax)
                  & (points[:, 1] >= box.ymin) & (points[:, 1] <= box.ymax))
        score += np.count_nonzero(inside) * _area(box) * .01
    return score


def _place_legend_classic(fig: Any, ax: Any, renderer: Any) -> None:
    legend = ax.get_legend()
    if (legend is None or not legend.get_visible() or legend._bbox_to_anchor is not None
            or legend._loc != 0):
        return  # Only loc="best" requests automatic placement.
    excluded = set(legend.findobj())
    texts = _visible_texts(fig, renderer, excluded)
    # The transform is unchanged throughout this placement search. Retain all
    # points and reuse display coordinates rather than sampling the data.
    offsets = {collection: collection.get_offset_transform().transform(collection.get_offsets())
               for collection in ax.collections
               if collection.get_visible() and hasattr(collection, 'get_offsets')
               and not isinstance(collection, (LineCollection, QuadMesh))}
    best_location, best_score = 1, None
    for location in range(1, 11):
        _legend_location(legend, location)
        box = legend.get_window_extent(renderer)
        area = max(_area(box), 1.)
        score = (max(0., area - _overlap(box, ax.bbox)) / area,
                 sum(_overlap(box, text) for text in texts) / area,
                 _data_overlap(ax, box, renderer, offsets) / area,
                 location)
        if best_score is None or score < best_score:
            best_location, best_score = location, score
    _legend_location(legend, best_location)
    legend._hedgehogs_finish_last_loc = best_location
    legend._hedgehogs_finish_requested_loc = 0
    legend._hedgehogs_finish_anchor = None
    # Data overlap is a placement preference, not a warning condition.
    if best_score is not None and best_score[0] > 1e-6:
        warnings.warn('Legend does not fit inside the axes; choose an explicit external anchor or a larger canvas.',
                      UserWarning, stacklevel=3)


def _place_legend(fig: Any, ax: Any, renderer: Any) -> None:
    from ._legend import hybrid
    hybrid(fig, ax, renderer)


def _bar_annotations(ax: Any) -> list[Any]:
    endpoints = []
    for container in ax.containers:
        if not isinstance(container, BarContainer):
            continue
        horizontal = container.orientation == 'horizontal'
        for patch in container.patches:
            endpoints.append((patch.get_x() + patch.get_width(), patch.get_y() + patch.get_height() / 2)
                             if horizontal else (patch.get_x() + patch.get_width() / 2,
                                                 patch.get_y() + patch.get_height()))
    return [text for text in ax.texts if isinstance(text, Annotation)
            and text.get_visible() and text.xycoords == 'data' and text.anncoords == 'offset points'
            and any(abs(text.xy[0] - x) < 1e-9 and abs(text.xy[1] - y) < 1e-9 for x, y in endpoints)]


def _bar_collisions(fig: Any, renderer: Any) -> int:
    return sum(_overlap(first.get_window_extent(renderer), second.get_window_extent(renderer)) > 0
               for ax in fig.axes for first, second in combinations(_bar_annotations(ax), 2))


def _separate_bar_labels(fig: Any, renderer: Any) -> None:
    for ax in fig.axes:
        labels = _bar_annotations(ax)
        placed: list[Any] = []
        for label in labels:
            position = label.get_position()
            box = label.get_window_extent(renderer)
            if not any(_overlap(box, other) for other in placed):
                placed.append(box)
                continue
            direction = 1 if label.get_ha() != 'right' else -1
            horizontal = label.get_ha() in ('left', 'right')
            # Move outward along the bar, retaining its endpoint and row.
            step = (box.width if horizontal else box.height) * 72 / fig.dpi + 2
            best, best_score = position, None
            for offset in (0, .5, 1., 1.5, 2.):
                candidate = (position[0] + direction * offset * step, position[1]) if horizontal else (
                    position[0], position[1] + (1 if label.get_va() != 'top' else -1) * offset * step)
                label.set_position(candidate)
                measured = label.get_window_extent(renderer)
                score = (_area(measured) - _overlap(measured, fig.bbox),
                         sum(_overlap(measured, other) for other in placed), offset)
                if best_score is None or score < best_score:
                    best, best_score = candidate, score
            label.set_position(best)
            placed.append(label.get_window_extent(renderer))


def _fit_bar_labels(fig: Any, renderer: Any) -> bool:
    """Reserve measured label space only on automatically scaled bar axes."""
    changed = False
    for ax in fig.axes:
        labels = _bar_annotations(ax)
        if not labels:
            continue
        for horizontal in (False, True):
            if not (ax.get_autoscalex_on() if horizontal else ax.get_autoscaley_on()):
                continue
            selected = [label for label in labels
                        if (label.get_ha() in ('left', 'right')) == horizontal]
            if not selected:
                continue
            index = 0 if horizontal else 1
            low, high = (ax.bbox.intervalx if horizontal else ax.bbox.intervaly)
            bounds = [label.get_window_extent(renderer) for label in selected]
            margin = renderer.points_to_pixels(4.)
            lower = min(box.x0 if horizontal else box.y0 for box in bounds) - margin
            upper = max(box.x1 if horizontal else box.y1 for box in bounds) + margin
            if lower >= low and upper <= high:
                continue
            transform = ax.transData.inverted()
            points = transform.transform([(min(low, lower), min(low, lower)),
                                          (max(high, upper), max(high, upper))])[:, index]
            setter = ax.set_xlim if horizontal else ax.set_ylim
            setter((points[0], points[1]), auto=True)
            changed = True
    return changed


def _retain_edits(fig: Any) -> None:
    state = getattr(fig, '_hedgehogs_style', None)
    if state is None:
        return
    names = {'fontsize', 'linewidth', 'linewidths', 'markersize', 'markeredgewidth', 'sizes'}
    for owner, properties in list(state.values.items()):
        for key in list(properties):
            if not key.startswith(('major.', 'minor.')):
                continue
            which, name = key.split('.', 1)
            options = getattr(owner, '_' + which + '_tick_kw', {})
            if name not in options:
                continue
            value = options[name]
            if name == 'labelsize' and isinstance(value, str):
                value = FontProperties(size=value).get_size_in_points()
            current = state._values(value)
            _, last, _ = properties[key]
            if current != last:
                properties[key] = (current, current, 1.)
                if name == 'labelsize' and 'finish_role.labelsize' in properties:
                    properties['finish_role.labelsize'] = None
        for name in names.intersection(properties):
            getter = getattr(owner, 'get_' + name, None)
            if getter is None:
                continue
            current = state._values(getter())
            _, last, _ = properties[name]
            if current != last:
                properties[name] = (current, current, 1.)
                role = 'finish_role.' + name
                if role in properties:
                    properties[role] = None


def _signature(fig: Any) -> tuple[Any, ...]:
    """Track supported geometry and author edits without retaining data copies."""
    def digest(value: Any) -> bytes:
        return blake2b(value.tobytes(), digest_size=16).digest()

    parts: list[Any] = [tuple(fig.get_size_inches()), fig.dpi, id(fig.get_layout_engine())]
    parts.extend((id(text), text.get_text(), str(text.get_fontproperties()), text.get_visible())
                 for text in fig.findobj(match=Text))
    parts.extend((id(text), repr(text.get_position())) for text in fig.texts)
    for ax in fig.axes:
        parts.append((id(ax), tuple(ax.get_xlim()), tuple(ax.get_ylim()),
                      tuple(round(float(value), 10) for value in ax.get_position().bounds),
                      ax.get_visible(), ax.xaxis.labelpad, ax.yaxis.labelpad))
        if getattr(ax, 'name', '') == '3d':
            parts.append((tuple(ax.get_zlim()), ax.elev, ax.azim, getattr(ax, 'roll', 0.),
                          tuple(ax.get_box_aspect()), ax.zaxis.labelpad))
        parts.extend((id(text), repr(text.get_position()), text.get_ha(), text.get_va()) for text in ax.texts)
        parts.extend((id(line), digest(line.get_xydata()), line.get_linewidth(),
                      line.get_markersize(), line.get_visible(), line.get_alpha()) for line in ax.lines)
        for collection in ax.collections:
            sizes = digest(collection.get_sizes()) if hasattr(collection, 'get_sizes') else None
            segments = tuple(digest(segment) for segment in collection.get_segments()) if isinstance(collection, LineCollection) else None
            parts.append((id(collection), digest(collection.get_offsets()), sizes, segments,
                          collection.get_visible(), repr(collection.get_alpha())))
        renderer = fig._get_renderer()
        parts.extend((id(patch), tuple(round(float(value), 8) for value in patch.get_window_extent(renderer).bounds),
                      patch.get_linewidth(), patch.get_visible(), patch.get_alpha()) for patch in ax.patches)
        legend = ax.get_legend()
        if legend is not None:
            from .legend import _outside_placement
            placement = _outside_placement(legend)
            anchor = (placement if placement is not None else
                      tuple(round(float(value), 8) for value in legend.get_bbox_to_anchor().bounds))
            parts.append((legend._loc, anchor))
    return tuple(parts)


@contextmanager
def _defer_auto_legends(fig):
    """Measure automatic legends without resolving their position repeatedly."""
    deferred = []
    try:
        for ax in fig.axes:
            legend = ax.get_legend()
            if (legend is None or not legend.get_visible() or legend._loc != 0
                    or legend._bbox_to_anchor is not None):
                continue
            deferred.append((legend, legend.get_in_layout()))
            _legend_location(legend, 1)
            legend.set_in_layout(False)
        yield
    finally:
        for legend, in_layout in deferred:
            _legend_location(legend, 0)
            legend.set_in_layout(in_layout)


def _restore_auto_legends(target: Any) -> None:
    # Revisit automatically anchored legends, while retaining author anchors.
    for ax in target.axes:
        legend = ax.get_legend()
        if (legend is not None and legend._bbox_to_anchor is None
                and getattr(legend, '_hedgehogs_finish_requested_loc', None) == 0
                and legend._loc == getattr(legend, '_hedgehogs_finish_last_loc', None)):
            _legend_location(legend, 0)
        if (legend is not None and getattr(legend, '_hedgehogs_finish_anchor', None) is not None
                and legend._bbox_to_anchor is legend._hedgehogs_finish_anchor):
            legend.set_bbox_to_anchor(None)
            _legend_location(legend, legend._hedgehogs_finish_requested_loc)


def _fit_default_category_canvas(fig: Any) -> None:
    """Give categorical bars and matrices room on an untouched default canvas."""
    original = getattr(fig, '_hedgehogs_default_canvas', None)
    axes = [ax for ax in fig.axes if not hasattr(ax, '_colorbar')]
    if original is None or tuple(fig.get_size_inches()) != original or len(axes) != 1:
        return
    ax = axes[0]
    renderer = fig._get_renderer()
    long_labels = (ax.xaxis.label.get_window_extent(renderer).width > .9 * fig.bbox.width
                   or ax.yaxis.label.get_window_extent(renderer).height > .9 * fig.bbox.height)
    if long_labels:
        ax._hedgehogs_dense_labels = True
        fig.set_size_inches(max(original[0], 4.76), max(original[1], 4.12))
    bars = [container for container in ax.containers
            if isinstance(container, BarContainer) and container.orientation == 'horizontal']
    count = max((len(container.patches) for container in bars), default=0)
    if count >= 6:
        width, height = fig.get_size_inches()
        fig.set_size_inches(max(width, 4.76), max(height, min(12., .26 * count + 1.)))
    elif ax.images or any(isinstance(item, QuadMesh) for item in ax.collections):
        def categorical(axis):
            if (not isinstance(axis.get_major_locator(), FixedLocator)
                    or isinstance(axis.get_major_formatter(), ScalarFormatter)):
                return False
            labels = [text.get_text() for text in axis.get_ticklabels()
                      if text.get_visible() and text.get_text()]
            if len(labels) < 2:
                return False
            try:
                for label in labels:
                    float(label.replace('\N{MINUS SIGN}', '-'))
                return False
            except ValueError:
                return True
        if categorical(ax.xaxis) or categorical(ax.yaxis):
            fig.set_size_inches(max(original[0], 4.76), max(original[1], 4.12))


def _compact_bar_values(fig: Any) -> None:
    """Compact raw float endpoint labels, leaving formatted strings untouched."""
    for ax in fig.axes:
        for container in ax.containers:
            if not isinstance(container, BarContainer) or container.orientation != 'horizontal':
                continue
            for patch in container.patches:
                value = patch.get_width()
                row = patch.get_y() + patch.get_height() / 2
                for text in ax.texts:
                    state = getattr(fig, '_hedgehogs_style', None)
                    properties = state.values.get(text, {}) if state is not None else {}
                    size = properties.get('fontsize', ((text.get_fontsize(),),))[0][0]
                    if (type(text) is Text and text.get_transform() is ax.transData
                            and not getattr(text, '_hedgehogs_font_explicit', False)
                            and abs(size - plt.rcParams['font.size']) < 1e-9
                            and text.get_text() == str(value) and len(text.get_text()) > 10
                            and abs(text.get_position()[1] - row) < 1e-9
                            and text.get_position()[0] >= patch.get_x() + value):
                        text.set_text(format(value, '.4g'))


def _compact_fixed_rows(fig: Any, renderer: Any) -> None:
    """Pack a rectangular fixed-aspect grid without resizing its panels."""
    axes = [ax for ax in fig.axes if ax.get_visible()]
    panels = [ax for ax in axes if not hasattr(ax, '_colorbar')]
    if not panels or fig.legends or any(not ax.get_in_layout() for ax in axes):
        return
    if any(not (ax.get_box_aspect() is not None
                or (ax.get_aspect() != 'auto' and ax.get_adjustable() == 'box'))
           or ax.child_axes for ax in panels):
        return
    title = fig._suptitle
    if any(text is not title and text.get_visible() for text in fig.texts):
        return

    specs = [ax.get_subplotspec() for ax in panels]
    if any(spec is None for spec in specs):
        return
    grid = specs[0].get_gridspec()
    rows, columns = grid.get_geometry()
    if (rows < 2 or len(specs) != rows * columns or len(set(specs)) != len(specs)
            or any(spec.get_gridspec() is not grid or spec.num1 != spec.num2 for spec in specs)):
        return

    row_index = {ax: spec.rowspan.start for ax, spec in zip(panels, specs, strict=True)}
    for ax in axes:
        if ax in row_index:
            continue
        parents = getattr(ax, '_colorbar_info', {}).get('parents', ())
        parent_rows = {row_index.get(parent) for parent in parents}
        if len(parent_rows) != 1 or None in parent_rows:
            return
        row_index[ax] = parent_rows.pop()

    groups: list[list[Any]] = [[] for _ in range(rows)]
    for ax in axes:
        groups[row_index[ax]].append(ax)

    decorations: dict[Any, Bbox] = {}
    for ax in axes:
        box = ax.get_tightbbox(renderer)
        if box is None:
            return
        # Matplotlib 3.10 collapses the long dimension of axis labels
        label_boxes = [axis.label.get_window_extent(renderer) for axis in (ax.xaxis, ax.yaxis)
                       if ax.axison and axis.get_visible() and axis.label.get_visible()
                       and axis.label.get_text()]
        box = Bbox.union([box, *label_boxes])
        if not np.isfinite(box.extents).all():
            return
        decorations[ax] = box
    bounds = [Bbox.union([decorations[ax] for ax in group]) for group in groups]
    labels = [[ax.xaxis.label.get_window_extent(renderer) for ax in group
               if not hasattr(ax, '_colorbar') and ax.xaxis.label.get_visible()
               and ax.get_xlabel()] for group in groups]
    if (any(box.x0 < fig.bbox.x0 or box.x1 > fig.bbox.x1 for box in bounds)
            or any(_overlap(left, right) > 0 for row in labels for left, right in combinations(row, 2))):
        warnings.warn('Fixed-aspect rows need more width for their labels; widen the figure or shorten the labels.',
                      UserWarning, stacklevel=3)
        return

    title_box = title.get_window_extent(renderer) if title is not None and title.get_visible() else None
    margin = renderer.points_to_pixels(4)
    content_height = 2 * margin + sum(box.height for box in bounds)
    gaps = rows - 1
    if title_box is not None:
        content_height += title_box.height
        gaps += 1

    crowded = (any(upper.y0 < lower.y1 for upper, lower in zip(bounds, bounds[1:]))
               or any(box.y0 < fig.bbox.y0 or box.y1 > fig.bbox.y1 for box in bounds)
               or (title_box is not None and title_box.y0 < bounds[0].y1))
    gap = min(renderer.points_to_pixels(6), (fig.bbox.height - content_height) / gaps)
    if gap < renderer.points_to_pixels(2):
        if crowded:
            warnings.warn('Fixed-aspect rows need more height for their labels; increase figure height or shorten the labels.',
                          UserWarning, stacklevel=3)
        return
    height = content_height + gaps * gap
    if not crowded and fig.bbox.height - height < renderer.points_to_pixels(.5):
        return

    width = fig.bbox.width
    panel_boxes = {ax: ax.bbox.frozen() for ax in axes}
    old_size = tuple(fig.get_size_inches())
    title_y = title.get_position()[1] * fig.bbox.height if title_box is not None else None
    fig.set_size_inches(old_size[0], height / fig.dpi)

    bottom = margin
    for group, box in zip(reversed(groups), reversed(bounds), strict=True):
        shift = bottom - box.y0
        for ax in group:
            panel = panel_boxes[ax]
            ax._set_position([panel.x0 / width, (panel.y0 + shift) / height,
                              panel.width / width, panel.height / height])
        bottom += box.height + gap
    if title_box is not None and title_y is not None:
        title.set_y((title_y + bottom - title_box.y0) / height)

    fig._hedgehogs_compact_sizes = old_size, tuple(fig.get_size_inches())


def prepare(fig: Figure) -> None:
    """Finish a figure in place; repeated calls do not rescale its artists."""
    if not isinstance(fig, Figure):
        raise TypeError('fig must be a Matplotlib Figure.')
    target: Any = fig
    # Restore point-sized bases from the existing style cache. This is an
    # explicit finishing choice; ordinary plt.show() retains legacy sizing.
    if (getattr(target, '_hedgehogs_finish_layout_locked', False)
            and getattr(target, '_hedgehogs_finish_signature', None) == _signature(target)):
        target.canvas.draw()
        if target._hedgehogs_finish_signature == _signature(target):
            if getattr(target, '_hedgehogs_finish_policy', None) != id(_place_legend):
                _restore_auto_legends(target)
                renderer = target._get_renderer()
                for ax in target.axes:
                    _place_legend(target, ax, renderer)
                target.canvas.draw()
                target._hedgehogs_finish_policy = id(_place_legend)
                target._hedgehogs_finish_signature = _signature(target)
            return
    _restore_auto_legends(target)
    compact_sizes = getattr(target, '_hedgehogs_compact_sizes', None)
    if compact_sizes is not None:
        original, compact = compact_sizes
        if tuple(target.get_size_inches()) == compact:
            target.set_size_inches(original)
        del target._hedgehogs_compact_sizes
    _fit_default_category_canvas(target)
    _compact_bar_values(target)
    from matplotlib.layout_engine import PlaceHolderLayoutEngine
    engine = target.get_layout_engine()
    if (isinstance(engine, PlaceHolderLayoutEngine)
            and engine is getattr(target, '_hedgehogs_finish_frozen_engine', None)):
        engine = getattr(target, '_hedgehogs_finish_engine', engine)
    if engine is not None:
        target.set_layout_engine(engine)
    target._hedgehogs_finish_layout_locked = False
    _retain_edits(target)
    target._hedgehogs_finished = True
    # GridSpec column indices are local to each grid.
    subplot_grids: dict[Any, list[Axes]] = {}
    for ax in target.axes:
        if not ax.get_visible() or ax.name != 'rectilinear' or hasattr(ax, '_colorbar'):
            continue
        spec = getattr(ax, 'get_subplotspec', lambda: None)()
        if spec is not None:
            subplot_grids.setdefault(spec.get_gridspec(), []).append(ax)
    for axes in subplot_grids.values():
        owner = axes[0].get_figure()
        if owner is not None and len(axes) > 1:
            owner.align_ylabels(axes)
    state = getattr(target, '_hedgehogs_style', None)
    ordinary = all(getattr(ax, 'get_subplotspec', lambda: None)() is not None
                   and not any(getattr(artist, '_hedgehogs_fixed_size', False) for artist in ax.findobj())
                   for ax in target.axes)
    if (state is not None and state.manage_margins and ordinary
            and (engine is None or isinstance(engine, PlaceHolderLayoutEngine))):
        keys = ('left', 'right', 'bottom', 'top', 'wspace', 'hspace')
        state.values.setdefault(target, {}).setdefault(
            'layout_base', {key: getattr(target.subplotpars, key) for key in keys})
    with _defer_auto_legends(target):
        # Resolve artist geometry without painting all data into the canvas.
        measure = getattr(target, 'draw_without_rendering', target.canvas.draw)
        measure()
        renderer = target._get_renderer()
        if state is not None:
            from .typography import refine_presentation
            refine_presentation(target, state, _bar_annotations)
            measure()
            renderer = target._get_renderer()
    if state is not None and state.manage_margins:
        from .legend import _outside_placement
        legends = [ax.get_legend() for ax in target.axes] + list(target.legends)
        outside = [legend for legend in legends if _outside_placement(legend) is not None
                   and legend.get_visible() and legend.get_in_layout()]
        # Fitting text can change its reserved space. Settle the coupled
        # constraints before freezing, only when managed content still clips.
        if outside:
            for _ in range(3):
                boxes = [ax.get_tightbbox(renderer, bbox_extra_artists=[])
                         for ax in target.axes if ax.get_visible()]
                boxes += [legend.get_window_extent(renderer) for legend in outside]
                if all(box is None or (box.x0 >= target.bbox.x0 and box.y0 >= target.bbox.y0
                                       and box.x1 <= target.bbox.x1 and box.y1 <= target.bbox.y1)
                       for box in boxes):
                    break
                measure()
    if state is not None and state.manage_margins:
        # Projected 3D labels can extend beyond the box measured by tight_layout.
        three_d = [ax for ax in target.axes if getattr(ax, 'name', '') == '3d' and ax.get_visible()]
        if three_d:
            target._hedgehogs_finish_layout_locked = True
            try:
                margin = renderer.points_to_pixels(3)
                for _ in range(8):
                    changed = False
                    for ax in three_d:
                        # Recheck projected tick text after the panel has moved.
                        boxes = [(axis, tick.label1.get_window_extent(renderer))
                                 for axis in ax._axis_map.values()
                                 for tick in axis.majorTicks[:len(axis.get_majorticklocs())]
                                 if tick.label1.get_visible() and tick.label1.get_text()]
                        for axis in ax._axis_map.values():
                            owned = state.values.get(axis, {}).get('finish_locator')
                            if (owned is not None and axis.get_major_locator() is owned[0]
                                    and owned[1] > 2
                                    and any(box.overlaps(other) for i, (owner, box) in enumerate(boxes)
                                            if owner is axis for j, (_, other) in enumerate(boxes) if i != j)):
                                budget = owned[1] - 1
                                owned[0].set_params(nbins=budget)
                                state.values[axis]['finish_locator'] = (owned[0], budget)
                                changed = True
                        labels = []
                        for axis in ax._axis_map.values():
                            if not axis.label.get_visible() or not axis.label.get_text():
                                continue
                            label_bounds = axis.label.get_window_extent(renderer)
                            labels.append(label_bounds)
                            values = state.values.get(axis, {})
                            owned_pad = values.get('finish_role.labelpad')
                            if (owned_pad is not None and abs(axis.labelpad - owned_pad) < 1e-6
                                    and any(label_bounds.overlaps(box) for _, box in boxes)):
                                pad = axis.labelpad + max(2., axis.label.get_fontsize() * .25)
                                axis.labelpad = pad
                                values['finish_role.labelpad'] = pad
                                values['labelpad'] = ((pad,), (pad,), 1.)
                                changed = True
                        bounds = ax.get_tightbbox(renderer)
                        # Older Matplotlib versions omit 3D axis labels here.
                        boxes_to_fit = labels + ([] if bounds is None else [bounds])
                        if not boxes_to_fit:
                            continue
                        bounds = Bbox.union(boxes_to_fit)
                        left = max(0., margin - bounds.x0) / target.bbox.width
                        right = max(0., bounds.x1 + margin - target.bbox.width) / target.bbox.width
                        bottom = max(0., margin - bounds.y0) / target.bbox.height
                        top = max(0., bounds.y1 + margin - target.bbox.height) / target.bbox.height
                        if max(left, right, bottom, top) < 1e-5:
                            continue
                        pos = ax.get_position()
                        if pos.width > left + right and pos.height > bottom + top:
                            ax.set_position([pos.x0 + left, pos.y0 + bottom,
                                             pos.width - left - right, pos.height - bottom - top])
                            changed = True
                    if not changed:
                        break
                    measure()
            finally:
                target._hedgehogs_finish_layout_locked = False
    for _ in range(3):
        if not _fit_bar_labels(target, renderer):
            break
        target.canvas.draw()
    _separate_bar_labels(target, renderer)
    for ax in target.axes:
        _place_legend(target, ax, renderer)
    target._hedgehogs_finish_engine = engine
    if engine is not None:
        target.set_layout_engine('none')
    target._hedgehogs_finish_frozen_engine = target.get_layout_engine()
    target._hedgehogs_finish_layout_locked = True
    if state is not None and state.manage_margins:
        _compact_fixed_rows(target, renderer)
    target.canvas.draw()
    if _bar_collisions(target, target._get_renderer()):
        warnings.warn('Bar value labels still overlap; increase the canvas or adjust their positions.',
                      UserWarning, stacklevel=2)
    target._hedgehogs_finish_policy = id(_place_legend)
    target._hedgehogs_finish_signature = _signature(target)


def show(fig: Figure | None = None, *, block: bool | None = None) -> None:
    """Finish and display only fig, or all open figures when omitted."""
    if fig is not None:
        prepare(fig)
        backend = str(plt.get_backend()).lower()
        if backend == 'inline' or 'matplotlib_inline' in backend:
            from IPython.display import display
            from matplotlib_inline import backend_inline
            display(fig)
            if backend_inline.InlineBackend.instance().close_figures:
                plt.close('all')
            # Explicit selection consumes the pending inline batch.
            setattr(backend_inline.show, '_to_draw', [])
            setattr(backend_inline.show, '_draw_called', False)
        else:
            from matplotlib.backend_bases import NonGuiException
            manager = fig.canvas.manager
            if manager is None:
                raise ValueError('Selected GUI figures must be created through pyplot.')
            try:
                manager.show()
            except NonGuiException as exc:
                warnings.warn(str(exc), UserWarning, stacklevel=2)
                return
            if fig.canvas.required_interactive_framework is None:
                return
            if block is None:
                block = not plt.isinteractive() and not hasattr(plt.show, '_needmain')
            if block:
                # A global GUI loop can wait for unrelated, hidden windows.
                canvas = fig.canvas
                callback = canvas.mpl_connect('close_event', lambda event: canvas.stop_event_loop())
                try:
                    canvas.start_event_loop(timeout=0)
                finally:
                    canvas.mpl_disconnect(callback)
    else:
        from matplotlib._pylab_helpers import Gcf
        for manager in Gcf.get_all_fig_managers():
            prepare(manager.canvas.figure)
        plt.show(block=block)

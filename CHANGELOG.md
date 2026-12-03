# Changelog

## 0.1.2 — 3 December 2026

- Align automatic y-axis labels within each subplot column when displaying or saving a figure. Preserve manually set label coordinates.

## 0.1.1 — 2 December 2026

- Save the full finished canvas by default, matching the standard `plots.show()` display. Pass `bbox_inches="tight"` to fit export bounds to visible content.
- Match default legend borders to the configured axes border width during display and export, even if Matplotlib's patch linewidth changes after the legend is created. Preserve custom legend border widths.

## 0.1.0 — 30 November 2026

See [Migrating to 0.1.0](docs/migration.md) for replacement calls and guidance on preserving custom panel labels and colour-bar styles.

### Breaking API changes

- Use `plots.grid()` and `plots.minor_ticks()` in place of `apply_grid()` and `enable_minor_ticks()`. Both accept `axis="x"`, `"y"` or `"both"`. The minor-tick helper updates only the selected linear axes.
- Use `ax` and `numbering` for panel labels, and `placement` and `ncols` for legends. Replace `annotate_panels()` with `plots.label()` and pass colour-bar labels to Matplotlib. Use `plots` for panel adjustments and `figures.align()` for alignment across figures.
- Rename the style options to `figsize`, `subplot_margins` and `scale_on_setup`. Set progress metrics with `Progress.set_metrics()` and use `Table(mode="live")` for live output.

### Plotting and examples

- Target a specific axes with `plots.legend(ax=...)` or `plots.decision_regions(ax=...)`. Use `plots.legend(shared=True, fig=...)` for a shared legend on a specific figure.
- Show a horizontal grid in the line example and enlarge the reaction-front example by focusing on the front while preserving equal physical axis scales and a shared colour scale per row.
- Include the gallery previews in the source distribution so the gallery can be built from the published source archive.

## 0.0.7 — 17 November 2026

- Compact fixed-aspect panel grids during display and export. Keep the figure width and panel dimensions while reserving space for row and colour-bar labels.

- Place row-shared vertical colour bars closer to their panels and increase default spacing between neighbouring panels.

- Match default plot, legend and colour-bar frames across panel counts and output sizes. Finish tick and legend text from the axis label size and retain colour fill in shallow bars.

- Align default horizontal and vertical colour bars with their panel edges, including individual and shared bars in a grid.

- Reuse resolved font sizes during figure finishing to reduce repeated work on multi-panel figures.

- Refresh the saved bar-chart preview in the plotting tutorial.

## 0.0.6 — 25 October 2026

- Preserve finished layout and typography across export renderers, including outside legends with fallback serif fonts.

- Reserve space for bar-end value labels on automatically scaled axes so labels clear the panel border. Preserve explicit axis limits.

- Add opt-in, environment-specific visual references for five representative figures, with mismatch diffs and explicit baseline generation.

- Fit automatic outside legends and bound default label enlargement for crowded layouts, including square prediction comparisons. Preserve data, limits, requested columns and explicit fonts or anchors.

## 0.0.5 — 24 October 2026

- Include documentation configuration, styles, scripts and reference data in source distributions, and support site builds without Git metadata.

- Apply consistent, bounded typography to all three axes, separate automatic ticks at shared corners and fit 3D axis labels inside the canvas while preserving explicit settings. Measure fallback-font spacing and include axis labels omitted by older Matplotlib bounds.

- Use the configured serif fallback for decision-tree text without repeated missing-Times font warnings.

- Default inside legends use bounded text and spacing during figure finishing, including shared legends. Axis typography, panel geometry and explicit font choices remain fixed; marker and patch outlines match their plotted sources.

## 0.0.4 — 18 October 2026

- Recognise the registered `inline` backend name as well as its module path for selected notebook display.

- Consume the current inline figure batch when selecting `plots.show(fig=...)`: display only that figure and remove all open figures from pyplot registration by default. Retain Figure objects for explicit saving or display and respect an explicit keep-open setting.

## 0.0.3 — 18 October 2026

- Avoid entering a GUI event loop when `plots.show(fig=...)` runs with a non-GUI backend, including headless Linux. The TestPyPI 0.0.2 candidate was not promoted to production because of this blocking path.

## 0.0.2 — 18 October 2026

- Make `plots.show(fig=...)` display only the selected figure, preserving other figures and suppressing the pending Jupyter inline flush.

- Add `figures.align(figures)` to match plotting boxes and automatic axis-label anchors across same-sized single-panel figures before export.

- Add centred titles to `plots.legend()` for panel and shared legends, with any column count.

- Add `plots.label()` for panel names, alphabetic or numeric bullets, optional halos and translucent label boxes. Accept axes grids directly and update labels on repeated calls.

- Add `plots.legend(shared=True)` for deduplicated common legends aligned with the panel grid. Preserve plotted marker outlines and reserve space for outside placement.

- Unify drawing, figure adjustments and output under `plots`. Retain former `figures` helper paths as compatibility imports.

- Apply `plots.square()` to all panels in the current figure by default, excluding colour bars. Retain `ax` for explicit panel selection.

- Preserve fitted title sizes during tight exports to prevent clipped text. Increase the default title padding from 6 to 7 pt.

- Align default single-panel vertical colour bars with the resolved plotting-box height.

- Add native attribution waterfall, dependence and decision plots with explicit ordering and preserved additive endpoints.

- Leave transparent gaps in tree connectors around branch labels, replacing opaque white label backgrounds.

- Add native Matplotlib `plots.force_plot()` and `plots.summary_plot()` for supplied single-output SHAP attributions, without JavaScript or a SHAP dependency.

- Add `categories` to `plots.decision_regions()` for legend display names mapped from original class labels.

- Keep panel typography independent of legend entry count. Adding example labels preserves axis, tick and title sizes.

- Match legend marker outlines to their plotted sources after figure finishing, including explicit edge widths.

- Let decision-region limits expand with added samples and refresh the vector background. Preserve explicit limits. Add `plots.legend(loc, domain, ncol)` for current-axes legends with inside or outside placement that clears labels and titles.

- Add `plots.decision_regions(X, y, classifier, markers=None, palette=None)` for two-feature classifiers. Accept arrays, lists, DataFrames and mappings of columns, retain model class order and draw on the current Matplotlib axes without adding a classifier-library dependency.

- Use audited hybrid placement for automatic legends in `plots.show()` and `plots.save()`. Keep conventional locations when they have no overlap or a free-position proposal does not improve the score. Data-only changes require at least 10% relative improvement. Explicit locations and anchors remain fixed; plotted data is neither sampled nor automatically rasterised.

- Verify representative Seaborn, scikit-learn, pandas and statsmodels plots through `plots.show()`. Give implicit categorical matrices and long axis titles space, and reserve side strips for figure legends. Preserve external canvas choices, explicit sizes and numerical content.

- Improve external importance plots by expanding untouched default canvases for dense horizontal categories and compacting long raw endpoint values. Preserve explicit canvas sizes, formatted labels and font choices. Document SHAP's `show=False` finishing sequence and the separate HTML renderer.

- Stabilise rendering-hook lifetimes and temporary caches across reset, third-party wrappers and failed draws. Verify axes consistency across equivalent presentation requirements, repeated finishing and edits.

- Remove the former top-level helper aliases, `subplots`, `journal_preset`, `set_journal_style` and `finalize`. Create axes with `plt.subplots()`, configure styles with `set_style(figure_size=figsize(...))`, and finish figures with `plots.show()` or `plots.save()`. Custom tick formatting remains with Matplotlib.

## 0.0.1 — 8 October 2026

- Initial Hedgehogs development release, adapted from Onsaemiro. Includes figure styling and finishing, native tree and pair plots, notebook and terminal tables, palettes and progress reporting.

- `plots.save()` accepts a complete filename such as `figure.pdf`, or an extensionless path with `formats` for multiple outputs. Conflicting format selections raise `ValueError`.

- Figure finishing refines default typography and numeric tick density while preserving explicit font options, custom ticks and plotted values.

- Progress iteration uses `Progress(iterable, ...)`; delays use the standard `time.sleep()`. API references are grouped under `docs/api`.

- Figure saving uses `plots.save(filename, fig=None, ...)`; the former top-level `export_figure()` is removed. `Table.to_dataframe()` exports formatted rows to an optional pandas or Polars backend.

- Default outlines use bounded panel-area scaling independently of typography, retaining their weight across aspect ratios and preserving small marker faces.

- Default data lines follow the same stroke scaling. Automatic legend placement searches inside the axes; explicit positions and external anchors are retained.

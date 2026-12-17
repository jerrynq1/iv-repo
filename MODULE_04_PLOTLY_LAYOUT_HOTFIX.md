# Module 4 Plotly Layout Hotfix

## Root cause
The legacy CSS selector `.chart-area svg` was left over from the previous custom SVG charts. Plotly renders its charts using nested SVG elements, so this selector forcibly assigned `height:300px` to Plotly's internal SVG layers. That broke Plotly's own layout calculations and caused chart content to overflow/overlap adjacent dashboard sections.

## Fix
- Narrow legacy SVG rules to direct child SVGs only.
- Give Plotly chart containers explicit bounded heights and clipping/containment.
- Keep Plotly's internal SVG sizing under Plotly control.
- Set the heatmap container height to match its computed Plotly layout height.
- Purge old Plotly instances when rendering empty-state messages.

## Scope
Frontend-only CSS/JS hotfix. No calculations, data, model assumptions, exposure conventions, or contract multiplier were changed. Multiplier remains 100.

## Validation
JavaScript syntax and ZIP integrity are checked during packaging. A real GitHub Pages/browser visual check is still required after deployment.

window.ChartConfig = (function() {
  function cssVar(name, fallback) {
    try {
      const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
      return v || fallback;
    } catch (_) {
      return fallback;
    }
  }

  const palette = {
    info: cssVar('--bs-info', '#0dcaf0'),
    success: cssVar('--bs-success', '#198754'),
    secondary: cssVar('--bs-secondary', '#6c757d'),
    muted: cssVar('--bs-gray-300', '#e9ecef')
  };

  const cutout = {
    base: cssVar('--chart-cutout', '62%'),
    sm: cssVar('--chart-cutout-sm', '55%'),
    md: cssVar('--chart-cutout-md', '60%')
  };

  const legendBox = {
    base: parseInt((cssVar('--chart-legend-box', '10px') || '10').toString().replace('px','')) || 10,
    sm: parseInt((cssVar('--chart-legend-box-sm', '9px') || '9').toString().replace('px','')) || 9
  };

  const breakpoints = { sm: 480, md: 768 };

  return { palette, cutout, legendBox, breakpoints };
})();



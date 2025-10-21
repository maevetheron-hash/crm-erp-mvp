document.addEventListener('DOMContentLoaded', function() {
  const canvas = document.getElementById('servicosChart');
  if (!canvas || !window.Chart) return;
  const ctx = canvas.getContext('2d');

  const CC = window.ChartConfig;
  const themePrimary = (CC && CC.palette.primary) || '#0d6efd';
  const themeSuccess = (CC && CC.palette.success) || '#198754';
  const themeInfo = (CC && CC.palette.info) || '#0dcaf0';
  const themeWarning = (CC && CC.palette.warning) || '#ffc107';
  const themeSecondary = (CC && CC.palette.secondary) || '#6c757d';

  const labels = JSON.parse(canvas.dataset.labels || '[]');
  const valuesMes = JSON.parse(canvas.dataset.valuesMes || '[]');
  const valuesTotal = JSON.parse(canvas.dataset.valuesTotal || '[]');

  const palette = [themePrimary, themeSuccess, themeInfo, themeWarning, themeSecondary];
  function colorAt(i) { return palette[i % palette.length]; }

  function makeVerticalGradient(hex) {
    const g = ctx.createLinearGradient(0, 0, 0, canvas.height);
    const rgb = (h) => {
      const s = h.replace('#', '');
      const v = parseInt(s.length === 3 ? s.split('').map(c => c + c).join('') : s, 16);
      return { r: (v >> 16) & 255, g: (v >> 8) & 255, b: v & 255 };
    };
    const { r, g: gg, b } = rgb(hex);
    g.addColorStop(0, `rgba(${r}, ${gg}, ${b}, 0.35)`);
    g.addColorStop(1, `rgba(${r}, ${gg}, ${b}, 0.95)`);
    return g;
  }

  let period = 'mes';
  function pickData() { return period === 'total' ? valuesTotal : valuesMes; }
  function hasData(arr) { return (arr || []).reduce((a, b) => a + b, 0) > 0; }
  function computeState() {
    const data = pickData();
    const noLabels = !(labels && labels.length);
    const emptyData = !hasData(data);
    return {
      noLabels,
      emptyData,
      data: noLabels ? [1] : (emptyData ? labels.map(() => 0) : data)
    };
  }

  let state = computeState();
  let colors = state.noLabels ? ['#e9ecef'] : labels.map((_, i) => makeVerticalGradient(colorAt(i)));

  const valueLabelsPlugin = {
    id: 'valueLabelsPlugin',
    afterDatasetsDraw(chart) {
      const { ctx } = chart;
      ctx.save();
      const meta = chart.getDatasetMeta(0);
      if (!meta || !meta.data) return;
      const sum = (chart.data.datasets[0].data || []).reduce((a, b) => a + b, 0) || 1;
      meta.data.forEach((arc, index) => {
        const value = chart.data.datasets[0].data[index];
        if (!value) return;
        const pct = ((value / sum) * 100).toFixed(0) + '%';
        const pos = arc.tooltipPosition();
        ctx.font = 'bold 12px system-ui, -apple-system, Segoe UI, Roboto, Arial';
        ctx.fillStyle = '#111827';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(pct, pos.x, pos.y);
      });
      ctx.restore();
    }
  };

  const chart = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: state.noLabels ? ['Sem dados'] : labels,
      datasets: [{
        data: state.data,
        backgroundColor: state.noLabels ? ['#e9ecef'] : colors,
        borderColor: '#fff',
        borderWidth: 2,
        hoverOffset: 8,
        spacing: 2
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { 
          position: 'right', 
          align: 'center', 
          labels: { 
            padding: 18, 
            usePointStyle: true, 
            boxWidth: 10, 
            boxHeight: 10,
            // garantir que TODOS os labels apareçam, mesmo com valor 0
            generateLabels(chart) {
              const data = chart.data;
              const ds = (data.datasets && data.datasets[0]) || {};
              const bg = ds.backgroundColor || [];
              const labels = data.labels || [];
              return labels.map((text, i) => ({
                text,
                fillStyle: Array.isArray(bg[i]) ? bg[i][1] : bg[i] || '#e9ecef',
                strokeStyle: '#fff',
                hidden: false,
                index: i
              }));
            }
          } 
        },
        datalabels: (window.ChartDataLabels ? { formatter: (v, ctx) => {
          const sum = (ctx.dataset.data || []).reduce((a, b) => a + b, 0) || 1;
          if (!v || !sum) return '';
          const pct = (v / sum) * 100;
          return pct >= 3 ? (pct >= 10 ? pct.toFixed(0)+'%' : pct.toFixed(1)+'%') : '';
        }, color: '#111827', font: { weight: '600', size: 12 } } : undefined)
      },
      cutout: (CC && CC.cutout && CC.cutout.base) || '62%',
      onResize: function(chart, size) {
        const w = size.width || canvas.clientWidth;
        const bp = (CC && CC.breakpoints) || { sm: 480, md: 768 };
        const co = (CC && CC.cutout) || { base: '62%', sm: '55%', md: '60%' };
        if (w < bp.sm) {
          chart.options.cutout = co.sm;
          chart.data.datasets[0].borderWidth = 1.5;
        } else if (w < bp.md) {
          chart.options.cutout = co.md;
          chart.data.datasets[0].borderWidth = 2;
        } else {
          chart.options.cutout = co.base;
          chart.data.datasets[0].borderWidth = 2;
        }
      }
    },
    plugins: window.ChartDataLabels ? [] : [valueLabelsPlugin]
  });

  function update(periodo) {
    period = periodo;
    state = computeState();
    chart.data.labels = state.noLabels ? ['Sem dados'] : labels;
    chart.data.datasets[0].data = state.data;
    chart.data.datasets[0].backgroundColor = state.noLabels ? ['#e9ecef'] : labels.map((_, i) => makeVerticalGradient(colorAt(i)));
    chart.update();
  }

  const btnMes = document.getElementById('toggleSvcMes');
  const btnTotal = document.getElementById('toggleSvcTotal');
  if (btnMes && btnTotal) {
    const setActive = (t) => { btnMes.classList.toggle('active', t === 'mes'); btnTotal.classList.toggle('active', t === 'total'); };
    btnMes.addEventListener('click', () => { setActive('mes'); update('mes'); });
    btnTotal.addEventListener('click', () => { setActive('total'); update('total'); });
  }
});






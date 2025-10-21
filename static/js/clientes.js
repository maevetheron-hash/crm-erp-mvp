document.addEventListener('DOMContentLoaded', function() {
  const canvas = document.getElementById('clientesChart');
  if (!canvas || !window.Chart) return;
  const ctx = canvas.getContext('2d');

  const CC = window.ChartConfig;
  const themeInfo = (CC && CC.palette.info) || '#0dcaf0';
  const themeSuccess = (CC && CC.palette.success) || '#198754';
  const themeSecondary = (CC && CC.palette.secondary) || '#6c757d';

  const parseNum = (v) => {
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  };
  let potenciais = parseNum(canvas.dataset.potenciais);
  let ativos = parseNum(canvas.dataset.ativos);
  let inativos = parseNum(canvas.dataset.inativos);

  const totalPotenciais = parseNum(canvas.dataset.potenciaisTotal);
  const totalAtivos = parseNum(canvas.dataset.ativosTotal);
  const totalInativos = parseNum(canvas.dataset.inativosTotal);

  // Fallback: se atributos estiverem ausentes ou inválidos, tenta ler dos contadores visíveis (removidos do template, mas mantemos por segurança)
  if (potenciais === null) {
    const el = document.getElementById('count-potenciais');
    potenciais = parseNum(el && el.textContent) ?? 0;
  }
  if (ativos === null) {
    const el = document.getElementById('count-ativos');
    ativos = parseNum(el && el.textContent) ?? 0;
  }
  if (inativos === null) {
    const el = document.getElementById('count-inativos');
    inativos = parseNum(el && el.textContent) ?? 0;
  }

  const labelPot = canvas.dataset.labelPotencial || 'Potencial';
  const labelAtv = canvas.dataset.labelAtivo || 'Ativo';
  const labelIna = canvas.dataset.labelInativo || 'Inativo';

  function pickData(period) {
    if (period === 'total' && (totalPotenciais !== null || totalAtivos !== null || totalInativos !== null)) {
      return [totalPotenciais ?? 0, totalAtivos ?? 0, totalInativos ?? 0];
    }
    return [potenciais, ativos, inativos];
  }

  let period = 'mes';
  let currentValues = pickData(period);
  const total = currentValues.reduce((a, b) => a + b, 0);
  const hasData = total > 0;

  function hexToRgb(hex) {
    const s = hex.replace('#', '');
    const bigint = parseInt(s.length === 3 ? s.split('').map(c => c + c).join('') : s, 16);
    return { r: (bigint >> 16) & 255, g: (bigint >> 8) & 255, b: bigint & 255 };
  }

  function makeVerticalGradient(hex) {
    const g = ctx.createLinearGradient(0, 0, 0, canvas.height);
    const { r, g: gg, b } = hexToRgb(hex);
    g.addColorStop(0, `rgba(${r}, ${gg}, ${b}, 0.35)`);
    g.addColorStop(1, `rgba(${r}, ${gg}, ${b}, 0.95)`);
    return g;
  }

  const baseColors = hasData ? [themeInfo, themeSuccess, themeSecondary] : ['#e9ecef'];
  let gradientFills = baseColors.map(c => makeVerticalGradient(c));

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

  const arcShadow = {
    id: 'arcShadow',
    beforeDatasetDraw(chart, args) {
      if (args.index !== 0) return;
      const { ctx } = chart;
      ctx.save();
      ctx.shadowColor = 'rgba(17, 24, 39, 0.10)';
      ctx.shadowBlur = 10;
      ctx.shadowOffsetX = 0;
      ctx.shadowOffsetY = 3;
    },
    afterDatasetDraw(chart, args) {
      if (args.index !== 0) return;
      chart.ctx.restore();
    }
  };

  const emptyLabel = canvas.dataset.emptyLabel || 'Sem dados';

  const chart = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: hasData ? [labelPot, labelAtv, labelIna] : [emptyLabel],
      datasets: [{
        data: hasData ? currentValues : [1],
        backgroundColor: hasData ? gradientFills : baseColors,
        borderColor: '#fff',
        borderWidth: 2,
        hoverOffset: 8,
        spacing: 2
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: {
        duration: 900,
        animateRotate: true,
        animateScale: true,
        easing: 'easeOutQuart'
      },
      plugins: {
        legend: {
          position: 'right',
          align: 'center',
          labels: {
            padding: 18,
            usePointStyle: true,
            boxWidth: 10,
            boxHeight: 10
          }
        },
        datalabels: getDatalabelsStyle('inside'),
        tooltip: {
          callbacks: {
            label: function(context) {
              const sum = (context.dataset.data || []).reduce((a, b) => a + b, 0) || 1;
              const pct = ((context.parsed / sum) * 100).toFixed(1);
              return hasData ? `${context.label}: ${context.parsed} (${pct}%)` : emptyLabel;
            }
          }
        }
      },
      layout: {
        padding: { top: 8, bottom: 8, left: 8, right: 8 }
      },
      cutout: (CC && CC.cutout.base) || '62%',
      // Espessura adaptativa para telas menores via cutout dinâmico
      onResize: function(chart, size) {
        const w = size.width || canvas.clientWidth;
        const bp = (CC && CC.breakpoints) || { sm: 480, md: 768 };
        const co = (CC && CC.cutout) || { base: '62%', sm: '55%', md: '60%' };
        const lb = (CC && CC.legendBox) || { base: 10, sm: 9 };
        if (w < bp.sm) {
          chart.options.cutout = co.sm;
          chart.data.datasets[0].borderWidth = 1.5;
          chart.options.plugins.legend.labels.boxWidth = lb.sm;
          chart.options.plugins.legend.labels.boxHeight = lb.sm;
        } else if (w < bp.md) {
          chart.options.cutout = co.md;
          chart.data.datasets[0].borderWidth = 2;
          chart.options.plugins.legend.labels.boxWidth = lb.base;
          chart.options.plugins.legend.labels.boxHeight = lb.base;
        } else {
          chart.options.cutout = co.base;
          chart.data.datasets[0].borderWidth = 2;
          chart.options.plugins.legend.labels.boxWidth = lb.base;
          chart.options.plugins.legend.labels.boxHeight = lb.base;
        }
      }
    },
    // Se ChartDataLabels estiver registrado, priorizamos ele e desativamos nosso plugin de rótulo
    plugins: [arcShadow].concat(window.ChartDataLabels ? [] : [valueLabelsPlugin])
  });

  // Legenda nativa do Chart.js restaurada

  // Renderiza legenda custom colada ao canvas
  try {
    const legendContainer = document.getElementById('clientesLegend');
    if (legendContainer) {
      const labels = chart.data.labels || [];
      const bg = chart.data.datasets[0].backgroundColor || [];
      legendContainer.innerHTML = '';
      labels.forEach((label, i) => {
        const item = document.createElement('div');
        item.className = 'legend-item';
        const dot = document.createElement('span');
        dot.className = 'legend-dot';
        const color = Array.isArray(bg[i]) ? bg[i][1] : bg[i] || '#6c757d';
        dot.style.background = color;
        const text = document.createElement('span');
        text.className = 'legend-label';
        text.textContent = label;
        item.appendChild(dot);
        item.appendChild(text);
        legendContainer.appendChild(item);
      });
    }
  } catch (e) {}

  function updateChart(periodo) {
    period = periodo;
    const values = pickData(period);
    const sum = values.reduce((a, b) => a + b, 0);
    const empty = sum === 0;
    chart.data.labels = empty ? [emptyLabel] : [labelPot, labelAtv, labelIna];
    chart.data.datasets[0].data = empty ? [1] : values;
    const colors = empty ? ['#e9ecef'] : [themeInfo, themeSuccess, themeSecondary];
    gradientFills = empty ? colors : colors.map(c => makeVerticalGradient(c));
    chart.data.datasets[0].backgroundColor = empty ? colors : gradientFills;
    chart.update();
  }

  function getDatalabelsStyle(mode) {
    const color = getComputedStyle(document.documentElement).getPropertyValue('--chart-label-color').trim() || '#111827';
    const strokeColor = 'transparent'; // remove contorno
    const base = {
      formatter: function(value, context) {
        const sum = (context.dataset.data || []).reduce((a, b) => a + b, 0) || 1;
        if (!sum || !value) return '';
        const pct = (value / sum) * 100;
        if (pct < 3) return '';
        const pctText = pct >= 10 ? pct.toFixed(0) + '%' : pct.toFixed(1) + '%';
        return pctText;
      },
      color,
      textStrokeColor: strokeColor,
      textStrokeWidth: 0,
      font: { weight: '600', size: 12, family: 'system-ui, -apple-system, Segoe UI, Roboto, Arial' },
      clamp: true,
      clip: false
    };
    if (mode === 'legend') {
      return Object.assign({}, base, { display: false });
    }
    if (mode === 'outside') {
      return Object.assign({}, base, { align: 'end', anchor: 'end', offset: 6 });
    }
    return Object.assign({}, base, { align: 'center', anchor: 'center' });
  }

  function setStyle(mode) {
    if (!chart.options.plugins.datalabels) return;
    chart.options.plugins.datalabels = getDatalabelsStyle(mode);
    chart.update();
  }

  const btnLegend = document.getElementById('styleLegend');
  const btnInside = document.getElementById('styleInside');
  const btnOutside = document.getElementById('styleOutside');
  const styleCurrent = document.getElementById('chartStyleCurrent');
  function applyStyle(mode, label) {
    setStyle(mode);
    if (styleCurrent && label) styleCurrent.textContent = label;
  }
  if (btnLegend) btnLegend.addEventListener('click', function(){ applyStyle('legend', 'Legenda'); });
  if (btnInside) btnInside.addEventListener('click', function(){ applyStyle('inside', 'Interno'); });
  if (btnOutside) btnOutside.addEventListener('click', function(){ applyStyle('outside', 'Externo'); });

  // Toggle buttons
  const btnMes = document.getElementById('toggleMes');
  const btnTotal = document.getElementById('toggleTotal');
  if (btnMes && btnTotal) {
    const setActive = (target) => {
      btnMes.classList.toggle('active', target === 'mes');
      btnTotal.classList.toggle('active', target === 'total');
    };
    btnMes.addEventListener('click', () => { setActive('mes'); updateChart('mes'); });
    btnTotal.addEventListener('click', () => { setActive('total'); updateChart('total'); });
  }

  try {
    console.log('[clientesChart]', { mes: { potenciais, ativos, inativos }, total: { potenciais: totalPotenciais, ativos: totalAtivos, inativos: totalInativos } });
  } catch (e) {}
});



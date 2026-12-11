/**
 * PhisGuard Web Application JS
 * Dashboard charts, animations, and real-time interactions
 */

'use strict';

// ── Load Chart.js from CDN ────────────────────────────────
(function loadChartJS() {
  if (typeof Chart !== 'undefined') return;
  const script = document.createElement('script');
  script.src = 'https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js';
  script.onload = () => {
    if (document.getElementById('activityChart')) initDashboardCharts();
  };
  document.head.appendChild(script);
})();

// ── Chart defaults ────────────────────────────────────────
function applyChartDefaults() {
  Chart.defaults.color = '#8bb4cc';
  Chart.defaults.borderColor = 'rgba(0, 212, 255, 0.08)';
  Chart.defaults.font.family = 'Inter, sans-serif';
  Chart.defaults.font.size = 11;
}

// ── Dashboard Charts ──────────────────────────────────────
let activityChart = null;
let distributionChart = null;

async function initDashboardCharts() {
  if (typeof Chart === 'undefined') return;
  applyChartDefaults();

  // Fetch live stats
  let stats = { total_analyzed: 0, phishing_detected: 0, legitimate_detected: 0, chart_data: null };
  try {
    const res = await fetch('/api/stats');
    if (res.ok) stats = await res.json();
  } catch (_) {}

  // ── Activity Line Chart ───────────────────────────────
  const actCtx = document.getElementById('activityChart')?.getContext('2d');
  if (actCtx) {
    const labels = stats.chart_data?.labels || generateTimeLabels(12);
    const phishingData = stats.chart_data?.phishing || generateDemoData(12, 0, 1);
    const confData = stats.chart_data?.confidence || generateDemoData(12, 0.3, 1.0);

    activityChart = new Chart(actCtx, {
      type: 'line',
      data: {
        labels,
        datasets: [
          {
            label: 'Phishing',
            data: phishingData,
            borderColor: '#ff4444',
            backgroundColor: 'rgba(255, 68, 68, 0.08)',
            fill: true,
            tension: 0.4,
            pointRadius: 4,
            pointBackgroundColor: '#ff4444',
          },
          {
            label: 'Confidence',
            data: confData,
            borderColor: '#00d4ff',
            backgroundColor: 'rgba(0, 212, 255, 0.05)',
            fill: true,
            tension: 0.4,
            pointRadius: 4,
            pointBackgroundColor: '#00d4ff',
            yAxisID: 'confidence',
          },
        ],
      },
      options: {
        responsive: true,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: { labels: { usePointStyle: true, padding: 16 } },
          tooltip: {
            backgroundColor: 'rgba(13, 31, 53, 0.95)',
            borderColor: 'rgba(0, 212, 255, 0.3)',
            borderWidth: 1,
            padding: 12,
          },
        },
        scales: {
          x: { grid: { color: 'rgba(0, 212, 255, 0.05)' } },
          y: {
            type: 'linear',
            display: true,
            position: 'left',
            ticks: { stepSize: 1 },
            grid: { color: 'rgba(0, 212, 255, 0.05)' },
          },
          confidence: {
            type: 'linear',
            display: true,
            position: 'right',
            min: 0, max: 1,
            grid: { drawOnChartArea: false },
          },
        },
      },
    });
  }

  // ── Distribution Doughnut Chart ───────────────────────
  const distCtx = document.getElementById('distributionChart')?.getContext('2d');
  if (distCtx) {
    const phishing = stats.phishing_detected || 0;
    const legit    = stats.legitimate_detected || 0;
    const total    = phishing + legit;

    distributionChart = new Chart(distCtx, {
      type: 'doughnut',
      data: {
        labels: ['Phishing', 'Legitimate'],
        datasets: [{
          data: total > 0 ? [phishing, legit] : [1, 2],
          backgroundColor: [
            'rgba(255, 68, 68, 0.8)',
            'rgba(0, 230, 118, 0.8)',
          ],
          borderColor: [
            'rgba(255, 68, 68, 1)',
            'rgba(0, 230, 118, 1)',
          ],
          borderWidth: 2,
          hoverOffset: 8,
        }],
      },
      options: {
        responsive: true,
        cutout: '72%',
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: 'rgba(13, 31, 53, 0.95)',
            borderColor: 'rgba(0, 212, 255, 0.3)',
            borderWidth: 1,
            callbacks: {
              label: (ctx) => {
                const val = ctx.raw;
                const pct = total > 0 ? ((val / total) * 100).toFixed(1) : '0.0';
                return ` ${ctx.label}: ${val} (${pct}%)`;
              },
            },
          },
        },
      },
    });

    // Center text plugin
    const centerTextPlugin = {
      id: 'centerText',
      beforeDraw(chart) {
        const { ctx, chartArea: { width, height } } = chart;
        ctx.save();
        const x = chart.canvas.getBoundingClientRect().width / 2;
        const y = height / 2 + chart.chartArea.top;
        ctx.fillStyle = '#e8f4f8';
        ctx.font = 'bold 22px Inter';
        ctx.textAlign = 'center';
        ctx.fillText(total.toLocaleString(), x, y - 6);
        ctx.fillStyle = '#4a7a9b';
        ctx.font = '11px Inter';
        ctx.fillText('Total Emails', x, y + 14);
        ctx.restore();
      },
    };
    Chart.register(centerTextPlugin);
    distributionChart.update();
  }
}

// ── Animated Counters ─────────────────────────────────────
function animateCounters() {
  const counters = document.querySelectorAll('[data-count]');
  counters.forEach(el => {
    const target = parseInt(el.dataset.count, 10);
    if (isNaN(target) || target === 0) return;

    let current = 0;
    const duration = 1200;
    const startTime = performance.now();

    function update(now) {
      const elapsed = now - startTime;
      const progress = Math.min(elapsed / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      current = Math.round(eased * target);
      el.textContent = current.toLocaleString();
      if (progress < 1) requestAnimationFrame(update);
    }
    requestAnimationFrame(update);
  });
}

// ── Accuracy Bar Animations ───────────────────────────────
function animateAccuracyBars() {
  const bars = document.querySelectorAll('.accuracy-fill');
  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        const bar = entry.target;
        const targetWidth = bar.style.width;
        bar.style.width = '0%';
        setTimeout(() => { bar.style.width = targetWidth; }, 100);
        observer.unobserve(bar);
      }
    });
  }, { threshold: 0.3 });
  bars.forEach(bar => observer.observe(bar));
}

// ── Live Stats Polling ────────────────────────────────────
let statsInterval = null;

function startStatsPolling(intervalMs = 10000) {
  if (statsInterval) clearInterval(statsInterval);
  statsInterval = setInterval(async () => {
    try {
      const res = await fetch('/api/stats');
      if (!res.ok) return;
      const data = await res.json();
      updateStatCards(data);
    } catch (_) {}
  }, intervalMs);
}

function updateStatCards(data) {
  const totalEl = document.querySelector('[data-count]');
  if (totalEl) totalEl.textContent = (data.total_analyzed || 0).toLocaleString();
}

// ── Toast Notification ────────────────────────────────────
function showToast(message, type = 'info') {
  const existing = document.getElementById('phisguard-toast');
  if (existing) existing.remove();

  const toast = document.createElement('div');
  toast.id = 'phisguard-toast';
  toast.style.cssText = `
    position: fixed;
    bottom: 2rem;
    right: 2rem;
    background: var(--bg-card, #0d1f35);
    border: 1px solid ${type === 'error' ? 'rgba(255,68,68,0.4)' : 'rgba(0,212,255,0.3)'};
    border-radius: 10px;
    padding: 1rem 1.5rem;
    color: #e8f4f8;
    font-size: 0.875rem;
    font-family: Inter, sans-serif;
    z-index: 9999;
    box-shadow: 0 8px 32px rgba(0,0,0,0.5);
    animation: slideUp 0.3s ease;
    max-width: 360px;
  `;
  toast.textContent = message;

  const style = document.createElement('style');
  style.textContent = '@keyframes slideUp { from { transform: translateY(20px); opacity: 0; } to { transform: translateY(0); opacity: 1; } }';
  document.head.appendChild(style);

  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), 4000);
}

// ── Helper: Generate demo data ────────────────────────────
function generateTimeLabels(n) {
  const labels = [];
  const now = new Date();
  for (let i = n - 1; i >= 0; i--) {
    const t = new Date(now - i * 60000);
    labels.push(t.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', hour12: false }));
  }
  return labels;
}

function generateDemoData(n, min, max) {
  return Array.from({ length: n }, () => +(Math.random() * (max - min) + min).toFixed(2));
}

// ── Init ──────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  animateCounters();
  animateAccuracyBars();

  // Start polling if on dashboard
  if (document.getElementById('activityChart')) {
    startStatsPolling(60000);
    // Retry chart init after Script loads
    if (typeof Chart === 'undefined') {
      const checkChart = setInterval(() => {
        if (typeof Chart !== 'undefined') {
          clearInterval(checkChart);
          initDashboardCharts();
        }
      }, 300);
    } else {
      initDashboardCharts();
    }
  }

  // Active nav link highlighting
  document.querySelectorAll('.nav-link').forEach(link => {
    if (link.href === window.location.href) link.classList.add('active');
  });
});

/* Dynamic Chart.js renderer fetching strictly real backend database records */
document.addEventListener('DOMContentLoaded', async () => {
  const attCanvas = document.getElementById('attendanceChart');
  const perfCanvas = document.getElementById('performanceChart');
  if (!attCanvas && !perfCanvas) return;

  try {
    const res = await fetch('/api/charts/');
    if (!res.ok) return;
    const data = await res.json();

    const pastelColors = ['#A78BFA', '#93C5FD', '#F9A8D4', '#6EE7B7', '#FDBA74', '#C4B5FD', '#7DD3FC'];

    if (attCanvas) {
      const hasData = data.attendance && data.attendance.labels && data.attendance.labels.length > 0;
      if (hasData) {
        new Chart(attCanvas, {
          type: 'bar',
          data: {
            labels: data.attendance.labels,
            datasets: [{
              label: 'Attendance %',
              data: data.attendance.values,
              backgroundColor: data.attendance.values.map((v) => v < 75 ? '#FCA5A5' : '#A78BFA'),
              borderRadius: 8,
              maxBarThickness: 42,
            }],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
              legend: { display: false },
              tooltip: { callbacks: { label: (ctx) => `${ctx.raw}%` } },
            },
            scales: {
              y: { beginAtZero: true, max: 100, grid: { color: '#F1F5F9' }, ticks: { callback: (v) => v + '%' } },
              x: { grid: { display: false } },
            },
          },
        });
      }
    }

    if (perfCanvas) {
      const hasSemData = data.performance && data.performance.semester_labels && data.performance.semester_labels.length > 0;
      if (hasSemData) {
        new Chart(perfCanvas, {
          type: 'line',
          data: {
            labels: data.performance.semester_labels,
            datasets: [{
              label: 'Average Percentage',
              data: data.performance.semester_avg_pct,
              borderColor: '#7C3AED',
              backgroundColor: 'rgba(167, 139, 250, 0.16)',
              fill: true,
              tension: 0.35,
              pointBackgroundColor: '#FFFFFF',
              pointBorderColor: '#7C3AED',
              pointBorderWidth: 2.5,
              pointRadius: 5,
            }],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
              legend: { display: false },
              tooltip: { callbacks: { label: (ctx) => `${ctx.raw}%` } },
            },
            scales: {
              y: { beginAtZero: true, max: 100, grid: { color: '#F1F5F9' }, ticks: { callback: (v) => v + '%' } },
              x: { grid: { display: false } },
            },
          },
        });
      }
    }

    const subjCanvas = document.getElementById('subjectMarksChart');
    if (subjCanvas && data.performance && data.performance.subject_labels && data.performance.subject_labels.length > 0) {
      new Chart(subjCanvas, {
        type: 'bar',
        data: {
          labels: data.performance.subject_labels,
          datasets: [{
            label: 'Percentage %',
            data: data.performance.subject_pct,
            backgroundColor: data.performance.subject_labels.map((_, i) => pastelColors[i % pastelColors.length]),
            borderRadius: 8,
            maxBarThickness: 42,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            y: { beginAtZero: true, max: 100, grid: { color: '#F1F5F9' }, ticks: { callback: (v) => v + '%' } },
            x: { grid: { display: false } },
          },
        },
      });
    }
  } catch (err) {
    console.error('Chart loading error:', err);
  }
});

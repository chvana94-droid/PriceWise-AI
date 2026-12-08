/**
 * Interactive Chart.js 4 rendering for PriceWise AI historical prices & seasonal averages.
 * Uses window.formatINR() and standard string concatenation for INR formatting.
 */

(function (global) {
  "use strict";

  var priceChartInstance = null;
  var seasonalChartInstance = null;

  function makeFlatSeries(length, value) {
    var arr = [];
    for (var i = 0; i < length; i += 1) {
      arr.push(value);
    }
    return arr;
  }

  function renderHistoricalPriceChart(canvasId, payload) {
    var canvas = document.getElementById(canvasId);
    if (!canvas || typeof global.Chart === "undefined" || !payload || !payload.dates) {
      return;
    }

    if (priceChartInstance) {
      priceChartInstance.destroy();
    }

    var n = payload.dates.length;
    var stats = payload.stats || {};
    var datasets = [
      {
        label: "Historical Price (₹)",
        data: payload.prices,
        borderColor: "#2563EB",
        backgroundColor: "rgba(37, 99, 235, 0.10)",
        borderWidth: 2.5,
        pointRadius: n <= 35 ? 3 : 0,
        pointHoverRadius: 5,
        fill: true,
        tension: 0.22,
      },
    ];

    if (n > 0 && stats.min_price !== undefined) {
      datasets.push({
        label: "Range Min (" + global.formatINR(stats.min_price) + ")",
        data: makeFlatSeries(n, stats.min_price),
        borderColor: "#16A34A",
        borderWidth: 1.2,
        borderDash: [5, 5],
        pointRadius: 0,
        fill: false,
      });
      datasets.push({
        label: "Range Avg (" + global.formatINR(stats.avg_price) + ")",
        data: makeFlatSeries(n, stats.avg_price),
        borderColor: "#64748B",
        borderWidth: 1.2,
        borderDash: [3, 3],
        pointRadius: 0,
        fill: false,
      });
      datasets.push({
        label: "Range Max (" + global.formatINR(stats.max_price) + ")",
        data: makeFlatSeries(n, stats.max_price),
        borderColor: "#DC2626",
        borderWidth: 1.2,
        borderDash: [5, 5],
        pointRadius: 0,
        fill: false,
      });
    }

    priceChartInstance = new global.Chart(canvas.getContext("2d"), {
      type: "line",
      data: {
        labels: payload.dates,
        datasets: datasets,
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: {
          mode: "index",
          intersect: false,
        },
        plugins: {
          legend: {
            position: "top",
            labels: { usePointStyle: true, boxWidth: 10 },
          },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                return ctx.dataset.label.split(" (")[0] + ": " + global.formatINR(ctx.parsed.y);
              },
            },
          },
        },
        scales: {
          x: {
            ticks: { maxTicksLimit: 10 },
            grid: { display: false },
          },
          y: {
            ticks: {
              callback: function (value) {
                return global.formatINR(value);
              },
            },
          },
        },
      },
    });
  }

  function renderSeasonalChart(canvasId, monthlyAvg) {
    var canvas = document.getElementById(canvasId);
    if (!canvas || typeof global.Chart === "undefined" || !monthlyAvg || !monthlyAvg.length) {
      return;
    }

    if (seasonalChartInstance) {
      seasonalChartInstance.destroy();
    }

    seasonalChartInstance = new global.Chart(canvas.getContext("2d"), {
      type: "bar",
      data: {
        labels: monthlyAvg.map(function (m) { return m.month; }),
        datasets: [
          {
            label: "Monthly Average Price (₹)",
            data: monthlyAvg.map(function (m) { return m.avg_price; }),
            backgroundColor: "rgba(37, 99, 235, 0.78)",
            borderColor: "#2563EB",
            borderWidth: 1,
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          tooltip: {
            callbacks: {
              label: function (ctx) {
                return "Avg Price: " + global.formatINR(ctx.parsed.y);
              },
            },
          },
        },
        scales: {
          y: {
            ticks: {
              callback: function (value) {
                return global.formatINR(value);
              },
            },
          },
        },
      },
    });
  }

  function updateRangeStatsSummary(stats) {
    var map = {
      rangeMinVal: stats.min_price,
      rangeAvgVal: stats.avg_price,
      rangeMaxVal: stats.max_price,
    };
    Object.keys(map).forEach(function (id) {
      var el = document.getElementById(id);
      if (el && map[id] !== undefined) {
        el.textContent = global.formatINR(map[id]);
      }
    });
  }

  function initHistoricalWidget(config) {
    var container = document.getElementById(config.containerId);
    if (!container) {
      return;
    }

    var spinner = document.getElementById(config.spinnerId);
    var sourceBadge = document.getElementById(config.sourceBadgeId);
    var buttons = container.querySelectorAll("[data-range]");

    function loadRange(rangeKey) {
      if (spinner) {
        spinner.classList.remove("d-none");
      }
      buttons.forEach(function (btn) {
        if (btn.getAttribute("data-range") === rangeKey) {
          btn.classList.add("btn-pw-primary");
          btn.classList.remove("btn-pw-outline");
        } else {
          btn.classList.remove("btn-pw-primary");
          btn.classList.add("btn-pw-outline");
        }
      });

      fetch("/api/products/" + encodeURIComponent(config.productId) + "/history?range=" + encodeURIComponent(rangeKey))
        .then(function (resp) {
          if (!resp.ok) {
            throw new Error("Failed to load historical price data.");
          }
          return resp.json();
        })
        .then(function (payload) {
          renderHistoricalPriceChart(config.canvasId, payload);
          updateRangeStatsSummary(payload.stats || {});
          if (config.seasonalCanvasId && payload.monthly_avg) {
            renderSeasonalChart(config.seasonalCanvasId, payload.monthly_avg);
          }
          if (sourceBadge && payload.data_source_label) {
            sourceBadge.textContent = payload.data_source_label;
          }
        })
        .catch(function (err) {
          console.error(err);
        })
        .finally(function () {
          if (spinner) {
            spinner.classList.add("d-none");
          }
        });
    }

    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        loadRange(btn.getAttribute("data-range"));
      });
    });

    loadRange(config.initialRange || "90D");
  }

  global.PriceWiseCharts = {
    initHistoricalWidget: initHistoricalWidget,
    renderHistoricalPriceChart: renderHistoricalPriceChart,
    renderSeasonalChart: renderSeasonalChart,
    renderModelComparisonChart: renderModelComparisonChart,
    renderFeatureImportanceChart: renderFeatureImportanceChart,
  };

  function renderModelComparisonChart(canvasId, metricsRows) {
    var canvas = document.getElementById(canvasId);
    if (!canvas || typeof global.Chart === "undefined" || !metricsRows || !metricsRows.length) {
      return;
    }

    var horizons = [7, 15, 30];
    var modelNames = ["Naive Baseline", "Linear Regression", "Random Forest", "XGBoost"];
    var colors = ["#94A3B8", "#3B82F6", "#10B981", "#7C3AED"];

    var datasets = modelNames.map(function (name, idx) {
      return {
        label: name,
        backgroundColor: colors[idx],
        borderRadius: 6,
        data: horizons.map(function (h) {
          var found = metricsRows.find(function (r) {
            return r.horizon_days === h && r.model_name === name;
          });
          return found ? found.mape : 0;
        }),
      };
    });

    new global.Chart(canvas.getContext("2d"), {
      type: "bar",
      data: {
        labels: ["7-Day", "15-Day", "30-Day"],
        datasets: datasets,
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          tooltip: {
            callbacks: {
              label: function (ctx) {
                return ctx.dataset.label + ": " + ctx.parsed.y + "% MAPE";
              },
            },
          },
        },
        scales: {
          y: {
            beginAtZero: true,
            ticks: {
              callback: function (v) { return v + "%"; },
            },
          },
        },
      },
    });
  }

  function renderFeatureImportanceChart(canvasId, items) {
    var canvas = document.getElementById(canvasId);
    if (!canvas || typeof global.Chart === "undefined" || !items || !items.length) {
      return;
    }

    var top = items.slice(0, 10).reverse();
    new global.Chart(canvas.getContext("2d"), {
      type: "bar",
      data: {
        labels: top.map(function (x) { return x.feature; }),
        datasets: [
          {
            label: "Relative Importance (%)",
            data: top.map(function (x) { return x.importance; }),
            backgroundColor: "rgba(124, 58, 237, 0.78)",
            borderColor: "#7C3AED",
            borderWidth: 1,
            borderRadius: 6,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: function (ctx) { return ctx.parsed.x + "% importance"; },
            },
          },
        },
        scales: {
          x: {
            beginAtZero: true,
            ticks: {
              callback: function (v) { return v + "%"; },
            },
          },
        },
      },
    });
  }
})(window);

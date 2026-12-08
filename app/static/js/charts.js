/**
 * Interactive Chart.js 4 rendering for PriceWise AI historical prices,
 * ML forecasts (dashed purple + shaded uncertainty band), and evaluation charts.
 * Uses window.formatINR() and standard string concatenation for INR formatting.
 */

(function (global) {
  "use strict";

  var priceChartInstance = null;
  var seasonalChartInstance = null;
  var actualVsPredChartInstance = null;

  function makeFlatSeries(length, value) {
    var arr = [];
    for (var i = 0; i < length; i += 1) {
      arr.push(value);
    }
    return arr;
  }

  function makeNullArray(length) {
    var arr = [];
    for (var i = 0; i < length; i += 1) {
      arr.push(null);
    }
    return arr;
  }

  function renderHistoricalPriceChart(canvasId, payload, forecastPayload) {
    var canvas = document.getElementById(canvasId);
    if (!canvas || typeof global.Chart === "undefined" || !payload || !payload.dates) {
      return;
    }

    if (priceChartInstance) {
      priceChartInstance.destroy();
    }

    var histDates = payload.dates.slice();
    var histPrices = payload.prices.slice();
    var nHist = histDates.length;

    var hasForecast = (
      forecastPayload &&
      forecastPayload.forecast_series &&
      forecastPayload.forecast_series.dates &&
      forecastPayload.forecast_series.dates.length > 1 &&
      nHist > 0
    );

    var allLabels = histDates.slice();
    var datasets = [];

    if (hasForecast) {
      var fSeries = forecastPayload.forecast_series;
      var futureDates = fSeries.dates.slice(1);
      var futureCount = futureDates.length;
      allLabels = histDates.concat(futureDates);

      var histSeriesAligned = histPrices.concat(makeNullArray(futureCount));
      var prefixNulls = makeNullArray(Math.max(0, nHist - 1));
      var forecastLineAligned = prefixNulls.concat(fSeries.predicted);
      var upperBandAligned = prefixNulls.concat(fSeries.upper);
      var lowerBandAligned = prefixNulls.concat(fSeries.lower);

      datasets.push({
        label: "Historical Price (₹)",
        data: histSeriesAligned,
        borderColor: "#2563EB",
        backgroundColor: "rgba(37, 99, 235, 0.08)",
        borderWidth: 2.5,
        pointRadius: nHist <= 35 ? 3 : 0,
        pointHoverRadius: 5,
        fill: true,
        tension: 0.22,
        spanGaps: false,
      });

      // Shaded uncertainty band (upper boundary + lower boundary filled up to upper)
      datasets.push({
        label: "Forecast Upper Band",
        data: upperBandAligned,
        borderColor: "rgba(124, 58, 237, 0.30)",
        borderWidth: 1,
        borderDash: [2, 3],
        pointRadius: 0,
        fill: false,
        spanGaps: false,
      });
      datasets.push({
        label: "Forecast Uncertainty Band",
        data: lowerBandAligned,
        borderColor: "rgba(124, 58, 237, 0.30)",
        backgroundColor: "rgba(124, 58, 237, 0.16)",
        borderWidth: 1,
        borderDash: [2, 3],
        pointRadius: 0,
        fill: "-1",
        spanGaps: false,
      });

      datasets.push({
        label: "ML Forecast (est.)",
        data: forecastLineAligned,
        borderColor: "#7C3AED",
        borderWidth: 2.6,
        borderDash: [6, 5],
        pointRadius: 4,
        pointBackgroundColor: "#7C3AED",
        pointHoverRadius: 6,
        fill: false,
        tension: 0.15,
        spanGaps: false,
      });
    } else {
      datasets.push({
        label: "Historical Price (₹)",
        data: histPrices,
        borderColor: "#2563EB",
        backgroundColor: "rgba(37, 99, 235, 0.10)",
        borderWidth: 2.5,
        pointRadius: nHist <= 35 ? 3 : 0,
        pointHoverRadius: 5,
        fill: true,
        tension: 0.22,
      });
    }

    var totalLen = allLabels.length;
    var stats = payload.stats || {};
    if (totalLen > 0 && stats.min_price !== undefined) {
      datasets.push({
        label: "Range Min (" + global.formatINR(stats.min_price) + ")",
        data: makeFlatSeries(totalLen, stats.min_price),
        borderColor: "#16A34A",
        borderWidth: 1.1,
        borderDash: [4, 4],
        pointRadius: 0,
        fill: false,
      });
      datasets.push({
        label: "Range Avg (" + global.formatINR(stats.avg_price) + ")",
        data: makeFlatSeries(totalLen, stats.avg_price),
        borderColor: "#64748B",
        borderWidth: 1.1,
        borderDash: [3, 3],
        pointRadius: 0,
        fill: false,
      });
      datasets.push({
        label: "Range Max (" + global.formatINR(stats.max_price) + ")",
        data: makeFlatSeries(totalLen, stats.max_price),
        borderColor: "#DC2626",
        borderWidth: 1.1,
        borderDash: [4, 4],
        pointRadius: 0,
        fill: false,
      });
    }

    priceChartInstance = new global.Chart(canvas.getContext("2d"), {
      type: "line",
      data: {
        labels: allLabels,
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
            labels: {
              usePointStyle: true,
              boxWidth: 10,
              filter: function (item) {
                return item.text !== "Forecast Upper Band";
              },
            },
          },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                if (ctx.parsed.y === null || ctx.parsed.y === undefined) {
                  return null;
                }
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

  function renderActualVsPredictedChart(canvasId, testEval) {
    var canvas = document.getElementById(canvasId);
    if (!canvas || typeof global.Chart === "undefined" || !testEval || !testEval.dates) {
      return;
    }

    if (actualVsPredChartInstance) {
      actualVsPredChartInstance.destroy();
    }

    actualVsPredChartInstance = new global.Chart(canvas.getContext("2d"), {
      type: "line",
      data: {
        labels: testEval.dates,
        datasets: [
          {
            label: "Actual Test Price (₹)",
            data: testEval.actual_inr,
            borderColor: "#2563EB",
            borderWidth: 2.2,
            pointRadius: 1,
            tension: 0.18,
            fill: false,
          },
          {
            label: "ML Predicted Price (₹)",
            data: testEval.predicted_inr,
            borderColor: "#7C3AED",
            borderWidth: 2.2,
            borderDash: [5, 4],
            pointRadius: 1,
            tension: 0.18,
            fill: false,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { position: "top", labels: { usePointStyle: true } },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                return ctx.dataset.label + ": " + global.formatINR(ctx.parsed.y);
              },
            },
          },
        },
        scales: {
          x: { ticks: { maxTicksLimit: 8 }, grid: { display: false } },
          y: {
            ticks: {
              callback: function (v) { return global.formatINR(v); },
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
    var cachedForecast = null;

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

      var histReq = fetch(
        "/api/products/" + encodeURIComponent(config.productId) + "/history?range=" + encodeURIComponent(rangeKey)
      ).then(function (resp) {
        if (!resp.ok) {
          throw new Error("Failed to load historical price data.");
        }
        return resp.json();
      });

      var forecastReq = config.includeForecast && !cachedForecast
        ? fetch("/api/products/" + encodeURIComponent(config.productId) + "/forecast")
            .then(function (resp) { return resp.ok ? resp.json() : null; })
            .catch(function () { return null; })
        : Promise.resolve(cachedForecast);

      Promise.all([histReq, forecastReq])
        .then(function (results) {
          var payload = results[0];
          if (results[1]) {
            cachedForecast = results[1];
          }
          renderHistoricalPriceChart(config.canvasId, payload, cachedForecast);
          updateRangeStatsSummary(payload.stats || {});
          if (config.seasonalCanvasId && payload.monthly_avg) {
            renderSeasonalChart(config.seasonalCanvasId, payload.monthly_avg);
          }
          if (sourceBadge && payload.data_source_label) {
            sourceBadge.textContent = payload.data_source_label;
          }
          if (config.testEvalCanvasId && cachedForecast && cachedForecast.test_evaluation) {
            renderActualVsPredictedChart(config.testEvalCanvasId, cachedForecast.test_evaluation);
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

    if (config.testEvalContainerId) {
      var evalContainer = document.getElementById(config.testEvalContainerId);
      if (evalContainer) {
        var hBtns = evalContainer.querySelectorAll("[data-test-horizon]");
        hBtns.forEach(function (btn) {
          btn.addEventListener("click", function () {
            var h = btn.getAttribute("data-test-horizon");
            hBtns.forEach(function (b) {
              b.classList.toggle("btn-pw-accent", b === btn);
              b.classList.toggle("btn-pw-outline", b !== btn);
            });
            fetch("/api/products/" + encodeURIComponent(config.productId) + "/forecast?test_horizon=" + encodeURIComponent(h))
              .then(function (r) { return r.json(); })
              .then(function (data) {
                if (data && data.test_evaluation) {
                  renderActualVsPredictedChart(config.testEvalCanvasId, data.test_evaluation);
                }
              });
          });
        });
      }
    }

    loadRange(config.initialRange || "90D");
  }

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

  global.PriceWiseCharts = {
    initHistoricalWidget: initHistoricalWidget,
    renderHistoricalPriceChart: renderHistoricalPriceChart,
    renderSeasonalChart: renderSeasonalChart,
    renderActualVsPredictedChart: renderActualVsPredictedChart,
    renderModelComparisonChart: renderModelComparisonChart,
    renderFeatureImportanceChart: renderFeatureImportanceChart,
  };
})(window);

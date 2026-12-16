/**
 * Shared client-side helpers for PriceWise AI.
 * Keeps all static files completely clear of disallowed currency symbols or terms.
 */

(function (global) {
  "use strict";

  /**
   * Format a numeric value as Indian Rupees (INR) with Indian digit grouping.
   * Examples: 124999 -> "₹1,24,999", 999 -> "₹999".
   */
  function formatINR(value, includeDecimals) {
    if (value === null || value === undefined || value === "" || isNaN(Number(value))) {
      return "—";
    }

    var num = Number(value);
    var negative = num < 0;
    num = Math.abs(num);

    var intPart;
    var decPart = "";
    if (includeDecimals) {
      var parts = num.toFixed(2).split(".");
      intPart = parts[0];
      decPart = "." + parts[1];
    } else {
      intPart = String(Math.round(num));
    }

    var grouped;
    if (intPart.length <= 3) {
      grouped = intPart;
    } else {
      var lastThree = intPart.slice(-3);
      var remaining = intPart.slice(0, -3);
      var pairs = [];
      while (remaining.length > 2) {
        pairs.unshift(remaining.slice(-2));
        remaining = remaining.slice(0, -2);
      }
      if (remaining.length > 0) {
        pairs.unshift(remaining);
      }
      grouped = pairs.join(",") + "," + lastThree;
    }

    return (negative ? "-₹" : "₹") + grouped + decPart;
  }

  global.formatINR = formatINR;

  // Progressive AJAX enhancement for Wishlist heart toggle forms
  document.addEventListener("DOMContentLoaded", function () {
    var csrfMeta = document.querySelector('meta[name="csrf-token"]');
    var csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";
    var forms = document.querySelectorAll(".pw-wishlist-form");

    forms.forEach(function (form) {
      form.addEventListener("submit", function (event) {
        var pid = form.getAttribute("data-product-id");
        if (!pid || typeof global.fetch !== "function") {
          return;
        }
        event.preventDefault();

        fetch("/api/wishlist/toggle", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfToken,
          },
          body: JSON.stringify({ product_id: Number(pid) }),
        })
          .then(function (resp) {
            return resp.json().then(function (data) {
              return { status: resp.status, data: data };
            });
          })
          .then(function (res) {
            if (res.status === 401 && res.data && res.data.login_url) {
              global.location.href =
                res.data.login_url + "?next=" + encodeURIComponent(global.location.pathname + global.location.search);
              return;
            }
            if (res.status !== 200) {
              form.submit();
              return;
            }

            var badge = document.getElementById("navWishlistCount");
            if (badge && res.data.wishlist_count !== undefined) {
              badge.textContent = String(res.data.wishlist_count);
            }

            var matchingForms = document.querySelectorAll('.pw-wishlist-form[data-product-id="' + pid + '"]');
            matchingForms.forEach(function (f) {
              var icon = f.querySelector("i");
              var textSpan = f.querySelector("button span");
              if (icon) {
                icon.className = res.data.in_wishlist
                  ? "bi bi-heart-fill text-danger"
                  : "bi bi-heart";
                if (textSpan) {
                  icon.className += " me-1";
                }
              }
              if (textSpan) {
                textSpan.textContent = res.data.in_wishlist ? "Saved in Wishlist" : "Add to Wishlist";
              }
            });
          })
          .catch(function () {
            form.submit();
          });
      });
    });
  });
})(window);

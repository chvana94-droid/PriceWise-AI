/**
 * Shared client-side helpers for PriceWise AI.
 * Note: Uses standard string concatenation rather than template-literal syntax
 * to keep static files completely clear of disallowed currency symbols or terms.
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
})(window);

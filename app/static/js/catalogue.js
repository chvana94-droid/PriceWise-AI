/**
 * Client-side filter UX enhancements for the Catalogue page.
 * Form submissions use standard GET parameters so browser Back/Forward works.
 */

document.addEventListener("DOMContentLoaded", function () {
  "use strict";

  var form = document.getElementById("catalogueFilterForm");
  var sortSelect = document.getElementById("filterSort");
  var minInput = document.getElementById("filterMinPrice");
  var maxInput = document.getElementById("filterMaxPrice");
  var errorBox = document.getElementById("priceRangeClientError");

  if (!form) {
    return;
  }

  function validatePriceRange() {
    if (!minInput || !maxInput || !errorBox) {
      return true;
    }
    var minVal = minInput.value.trim();
    var maxVal = maxInput.value.trim();
    if (minVal !== "" && maxVal !== "" && Number(minVal) > Number(maxVal)) {
      errorBox.textContent = "Minimum ₹ price cannot be greater than Maximum ₹ price.";
      errorBox.classList.remove("d-none");
      return false;
    }
    errorBox.textContent = "";
    errorBox.classList.add("d-none");
    return true;
  }

  if (sortSelect) {
    sortSelect.addEventListener("change", function () {
      if (validatePriceRange()) {
        form.submit();
      }
    });
  }

  form.addEventListener("submit", function (event) {
    if (!validatePriceRange()) {
      event.preventDefault();
    }
  });
});

// A line's page (#43): buttons filter its cards by kind. The buttons are hidden in
// the page and shown here, so without JavaScript every card shows and none is dead.
(function () {
  "use strict";
  var filters = document.querySelector(".filters");
  var cards = document.querySelectorAll(".line-cards li");
  if (!filters || !cards.length) {
    return;
  }
  var buttons = filters.querySelectorAll("button");
  filters.hidden = false;
  buttons.forEach(function (button) {
    button.addEventListener("click", function () {
      var kind = button.dataset.kind;
      buttons.forEach(function (other) {
        other.setAttribute("aria-pressed", String(other === button));
      });
      cards.forEach(function (card) {
        card.hidden = Boolean(kind) && card.dataset.kind !== kind;
      });
    });
  });
})();

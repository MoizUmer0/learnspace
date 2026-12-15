// FAQ Accordion: Close other questions when one is opened
const allQuestions = document.querySelectorAll('details');

allQuestions.forEach(function (item) {
  item.addEventListener('toggle', function () {
    if (item.open) {
      allQuestions.forEach(function (otherItem) {
        if (otherItem !== item) {
          otherItem.open = false;
        }
      });
    }
  });
});

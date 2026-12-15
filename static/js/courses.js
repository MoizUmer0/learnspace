// Instant category filter on the courses page.
// Without JavaScript the category links still work: the server filters the list.
const categoryButtons = document.querySelectorAll('nav[aria-label="Course categories"] a[data-category]');
const courseCards = document.querySelectorAll('main .grid > div[data-category]');
const counterText = document.getElementById('course-count');
const activeClasses = ['!border-[#176b52]', '!bg-[#176b52]', '!text-white'];

categoryButtons.forEach(function (button) {
  button.addEventListener('click', function (event) {
    event.preventDefault();

    const selectedCategory = button.dataset.category;
    let visibleCount = 0;

    categoryButtons.forEach(function (btn) {
      btn.classList.remove.apply(btn.classList, activeClasses);
      btn.removeAttribute('aria-current');
    });
    button.classList.add.apply(button.classList, activeClasses);
    button.setAttribute('aria-current', 'true');

    courseCards.forEach(function (card) {
      if (selectedCategory === 'all' || card.dataset.category === selectedCategory) {
        card.style.display = 'block';
        visibleCount++;
      } else {
        card.style.display = 'none';
      }
    });

    if (counterText) {
      counterText.textContent = visibleCount + (visibleCount === 1 ? ' course' : ' courses') + ' available';
    }

    // Keep the address bar in sync so the filtered page can be shared or refreshed.
    history.replaceState(null, '', button.getAttribute('href'));
  });
});

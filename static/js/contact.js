// Checks the contact form in the browser before it is sent to the server.
// The server checks everything again and saves the message.
const contactForm = document.querySelector('main form');
const fullNameInput = document.getElementById('contact-name');
const emailInput = document.getElementById('contact-email');
const subjectInput = document.getElementById('subject');
const messageInput = document.getElementById('message');
const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

if (contactForm) {
  contactForm.addEventListener('submit', function (event) {
    let problem = null;
    let field = null;

    if (fullNameInput.value.trim() === '') {
      problem = 'Please enter your full name.'; field = fullNameInput;
    } else if (emailInput.value.trim() === '') {
      problem = 'Please enter your email address.'; field = emailInput;
    } else if (!emailPattern.test(emailInput.value.trim())) {
      problem = 'Please enter a valid email address, like name@example.com.'; field = emailInput;
    } else if (subjectInput.value.trim() === '') {
      problem = 'Please enter a subject.'; field = subjectInput;
    } else if (messageInput.value.trim() === '') {
      problem = 'Please enter your message.'; field = messageInput;
    }

    if (problem) {
      event.preventDefault();
      alert(problem);
      field.focus();
    }
  });
}

// Navigation uses ordinary links and remains available without JavaScript.
// Language links open the corresponding page in the other language.
document.querySelectorAll('.language-switch a').forEach(link => {
  link.addEventListener('click', () => {
    if (location.hash) link.hash = location.hash;
  });
});

const queryField = document.querySelector("#query");

document.querySelectorAll("[data-example]").forEach((exampleButton) => {
  exampleButton.addEventListener("click", () => {
    queryField.value = exampleButton.dataset.example;
    queryField.focus();
  });
});

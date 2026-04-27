document.querySelectorAll('input[inputmode="numeric"]').forEach((input) => {
  input.addEventListener("input", () => {
    input.value = input.value.replace(/\D/g, "").slice(0, 6);
  });
});

window.addEventListener("DOMContentLoaded", () => {
  document.body.classList.add("page-ready");
});

document.querySelectorAll("form[data-transition='checkpoint']").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (form.dataset.submitted === "true") {
      return;
    }

    event.preventDefault();
    form.dataset.submitted = "true";
    document.body.classList.add("route-leaving");
    setTimeout(() => form.submit(), 520);
  });
});

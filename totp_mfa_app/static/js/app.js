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

function copyText(value, button) {
  navigator.clipboard.writeText(value).then(() => {
    const original = button.textContent;
    button.textContent = "Copied";
    setTimeout(() => {
      button.textContent = original;
    }, 1200);
  });
}

document.querySelectorAll("[data-copy]").forEach((button) => {
  button.addEventListener("click", () => {
    copyText(button.dataset.copy, button);
  });
});

document.querySelectorAll("[data-copy-all]").forEach((button) => {
  button.addEventListener("click", () => {
    const codes = [...document.querySelectorAll(".code-item code")]
      .map((code) => code.textContent.trim())
      .join("\n");
    copyText(codes, button);
  });
});

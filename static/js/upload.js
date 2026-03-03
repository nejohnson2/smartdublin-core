document.addEventListener("DOMContentLoaded", function () {
  const dropZone = document.getElementById("drop-zone");
  const fileInput = document.getElementById("image-input");
  const previewContainer = document.getElementById("preview-container");
  const imagePreview = document.getElementById("image-preview");
  const fileInfo = document.getElementById("file-info");
  const submitBtn = document.getElementById("submit-btn");
  const form = document.getElementById("upload-form");
  const loadingOverlay = document.getElementById("loading-overlay");

  // Click on drop zone triggers file input (skip if click was on the input itself)
  dropZone.addEventListener("click", function (e) {
    if (e.target !== fileInput) {
      fileInput.click();
    }
  });

  // Prevent default drag behaviors
  ["dragenter", "dragover", "dragleave", "drop"].forEach(function (eventName) {
    dropZone.addEventListener(eventName, function (e) {
      e.preventDefault();
      e.stopPropagation();
    });
  });

  // Highlight on drag over
  ["dragenter", "dragover"].forEach(function (eventName) {
    dropZone.addEventListener(eventName, function () {
      dropZone.classList.add("drop-zone-active");
    });
  });

  ["dragleave", "drop"].forEach(function (eventName) {
    dropZone.addEventListener(eventName, function () {
      dropZone.classList.remove("drop-zone-active");
    });
  });

  // Handle dropped files
  dropZone.addEventListener("drop", function (e) {
    var files = e.dataTransfer.files;
    if (files.length > 0) {
      fileInput.files = files;
      showPreview(files[0]);
    }
  });

  // Handle file input change
  fileInput.addEventListener("change", function () {
    if (fileInput.files.length > 0) {
      showPreview(fileInput.files[0]);
    }
  });

  function showPreview(file) {
    if (!file.type.startsWith("image/")) {
      return;
    }

    var reader = new FileReader();
    reader.onload = function (e) {
      imagePreview.src = e.target.result;
      previewContainer.hidden = false;
      var sizeMB = (file.size / (1024 * 1024)).toFixed(2);
      fileInfo.textContent = file.name + " (" + sizeMB + " MB)";
      submitBtn.disabled = false;
    };
    reader.readAsDataURL(file);
  }

  // Show loading overlay on form submit
  form.addEventListener("submit", function () {
    if (fileInput.files.length === 0) {
      return;
    }
    submitBtn.disabled = true;
    loadingOverlay.hidden = false;
  });
});

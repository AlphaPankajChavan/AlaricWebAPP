document.addEventListener("DOMContentLoaded", function () {
    // Function to select buttons and update their styles
    function selectButton(buttons, selectedButtonId) {
        buttons.forEach(button => {
            if (button.id === selectedButtonId) {
                button.classList.add("selected");
            } else {
                button.classList.remove("selected");
            }
        });
    }

    // Function to update the displayed image based on state and mode
    function updateImage() {
        const state = document.querySelector("#openBtn").classList.contains("selected") ? "open" : "close";
        const mode = document.querySelector("#gamingBtn").classList.contains("selected") ? "gaming" : "work";
        const image = document.getElementById("mainImage");

        if (state === "open" && mode === "work") {
            image.src = "./assests/images/screen2-work.svg";
        } else if (state === "open" && mode === "gaming") {
            image.src = "./assests/images/screen2-gaming.svg";
        } else if (state === "close" && mode === "work") {
            image.src = "./assests/images/screen2-close-work.svg";
        } else if (state === "close" && mode === "gaming") {
            image.src = "./assests/images/screen2-close-gaming.svg";
        }
    }

    // Set up event listeners for state buttons
    const stateButtons = Array.from(document.querySelectorAll('#openBtn, #closeBtn'));
    stateButtons.forEach(button => {
        button.addEventListener('click', () => {
            selectButton(stateButtons, button.id);
            updateImage(); // Update image on state button click
        });
    });

    // Set up event listeners for mode buttons
    const modeButtons = Array.from(document.querySelectorAll('#gamingBtn, #workBtn'));
    modeButtons.forEach(button => {
        button.addEventListener('click', () => {
            selectButton(modeButtons, button.id);
            updateImage(); // Update image on mode button click
        });
    });

    // Initialize image display
    updateImage();

    // Range slider functionality
    const slider = document.querySelector(".range-slider");
    const rangeTrack = document.querySelector(".range-track");
    const points = document.querySelectorAll(".range-track div");
    const pointPositions = Array.from(points).map(point => point.offsetLeft);
    let isDragging = false;

    slider.addEventListener("mousedown", function (e) {
        isDragging = true;
        document.addEventListener("mousemove", onMouseMove);
        document.addEventListener("mouseup", onMouseUp);
    });

    function onMouseMove(e) {
        if (isDragging) {
            const trackRect = rangeTrack.getBoundingClientRect();
            const newLeft = e.clientX - trackRect.left - slider.offsetWidth / 2;
            const clampedLeft = Math.max(0, Math.min(newLeft, trackRect.width - slider.offsetWidth));
            slider.style.left = clampedLeft + "px";
        }
    }

    function onMouseUp(e) {
        if (isDragging) {
            const trackRect = rangeTrack.getBoundingClientRect();
            const currentLeft = parseFloat(slider.style.left);
            const closestPoint = pointPositions.reduce((prev, curr) =>
                Math.abs(curr - currentLeft) < Math.abs(prev - currentLeft) ? curr : prev);
            slider.style.left = closestPoint + "px";
            isDragging = false;
            document.removeEventListener("mousemove", onMouseMove);
            document.removeEventListener("mouseup", onMouseUp);
        }
    }

    function snapToNearestPoint() {
        const trackRect = rangeTrack.getBoundingClientRect();
        const currentLeft = parseFloat(slider.style.left) || 0;
        const closestPoint = pointPositions.reduce((prev, curr) =>
            Math.abs(curr - currentLeft) < Math.abs(prev - currentLeft) ? curr : prev);

        slider.style.left = closestPoint + "px";
    }
    snapToNearestPoint();

    // Toggle dull effect on switch image click
    const switchImage = document.getElementById("switchImage");
    let isDull = false;

    switchImage.addEventListener('click', function () {
        isDull = !isDull;
        if (isDull) {
            document.body.classList.add("dull");
            document.querySelector('.leftnavbar').classList.add("active"); // Make sure leftnavbar remains active
            switchImage.classList.add("active");
        } else {
            document.body.classList.remove("dull");
            document.querySelector('.leftnavbar').classList.remove("active");
            switchImage.classList.remove("active");
        }
    });
});

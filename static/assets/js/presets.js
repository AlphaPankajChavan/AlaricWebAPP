document.addEventListener("DOMContentLoaded", function () {
    const gamingPresetBtn = document.getElementById('gamingBtn');
    const workPresetBtn = document.getElementById('workBtn');
    const gamingPresets = document.getElementById('gamingPresets');
    const workPresets = document.getElementById('workPresets');
    const gamingPresetItems = document.querySelectorAll('.preset-item');
    const workPresetItems = document.querySelectorAll('.work-preset-item');
    const yourPresetItems = document.querySelectorAll('.your-presets-item-content');

    function showGamingPresets() {
        gamingPresets.style.display = 'block';
        workPresets.style.display = 'none';
        gamingPresetBtn.classList.add('active');
        workPresetBtn.classList.remove('active');
    }

    function showWorkPresets() {
        gamingPresets.style.display = 'none';
        workPresets.style.display = 'block';
        gamingPresetBtn.classList.remove('active');
        workPresetBtn.classList.add('active');
    }

    gamingBtn.addEventListener('click', showGamingPresets);
    workBtn.addEventListener('click', showWorkPresets);

    // Set default selected button to "Gaming"
    showGamingPresets();

    function handlePresetClick(event) {
        const allPresetItems = document.querySelectorAll('.preset-item, .your-presets-item-content, .work-preset-item');

        // Remove existing borders and stars
        allPresetItems.forEach(item => {
            item.style.border = 'none';
            const existingStar = item.querySelector('.star-icon');
            if (existingStar) {
                existingStar.remove();
            }
        });

        // Add border to the clicked item
        event.currentTarget.style.border = '3px solid #6200ea';

        // Add star image to the clicked item
        const starImg = document.createElement('img');
        starImg.src = './assests/images/Star 23.svg';
        starImg.classList.add('star-icon');
        event.currentTarget.prepend(starImg);
    }

    gamingPresetBtn.addEventListener('click', showGamingPresets);
    workPresetBtn.addEventListener('click', showWorkPresets);

    gamingPresetItems.forEach(item => {
        item.addEventListener('click', handlePresetClick);
    });

    workPresetItems.forEach(item => {
        item.addEventListener('click', handlePresetClick);
    });

    yourPresetItems.forEach(item => {
        item.addEventListener('click', handlePresetClick);
    });
});

// Apply colors to the divs
const gamingPresetColors = ['#ff5733', '#33ff57', '#3357ff', '#f333ff', '#ff5733', '#33ff57', '#3357ff', '#f333ff'];
const workPresetColors = ['#c6e0ff', '#e3f0ff', '#f4fef9', '#ffeece', '#ffe2ab'];
const yourPresetColors = ['#00ff9f', '#39FF14', '#FDB813'];

function assignColors(elements, colors) {
    elements.forEach((item, index) => {
        item.style.backgroundColor = colors[index % colors.length];
    });
}

const gamingPresetItems = document.querySelectorAll('#gamingPresets .preset-item');
assignColors(gamingPresetItems, gamingPresetColors);

const workPresetItems = document.querySelectorAll('#workPresets .work-preset-item');
assignColors(workPresetItems, workPresetColors);

const yourPresetItems = document.querySelectorAll('.your-presets-item-content');
assignColors(yourPresetItems, yourPresetColors);

// Apply a gradient to one of the preset items
function applyGradientToElement(element, colors) {
    element.style.background = `linear-gradient(180deg, ${colors.join(', ')})`;
}

const gradientColors = ['#3357ff', '#f333ff', '#ff5733'];
applyGradientToElement(gamingPresetItems[0], gradientColors);

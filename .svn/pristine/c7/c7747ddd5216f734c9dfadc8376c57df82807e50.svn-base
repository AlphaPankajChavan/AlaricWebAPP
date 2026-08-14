$(document).ready(function () {
    // ... your existing code ...

    function updateRequestMob() {
        $.ajax({
            url: NOTIFY_AJAX_URL, // Global variable set in your Django template
            type: "GET",
            dataType: "json",
            success: function (response) {
                //console.log(response, "notttttttttt");
                if (response.request_mob) {
                    //console.log('display notttttt');
                    $("#requestAlert").removeClass("d-none").css("display", "flex");
                } else if (!response.request_mob){
                    $("#requestAlert").addClass("d-none");
                }
    
                if (response.logged_user == 0) {
                    window.location.href = login;
                }
    
                const allPresetItems = document.querySelectorAll('.preset-item, .your-presets-item-content, .work-preset-item');
                if (allPresetItems.length > 0) {
                    presetid1 = response.presetid;
                    //console.log(presetid1);
    
                    // Remove existing borders and star icons
                    allPresetItems.forEach(item => {
                        item.style.border = 'none';
                        const existingStar = item.querySelector('.star-icon');
                        if (existingStar) {
                            existingStar.remove();
                        }
                    });
    
                    // Highlight the selected preset by adding a white border
                    allPresetItems.forEach(item => {
                        const selectedPresetID = item.getAttribute('data-preset-id');
                        if (presetid1 != null && selectedPresetID == presetid1) {
                            item.style.border = '2px solid white';
                        }
                    });
    
                    // Get preset-related elements from the DOM
                    const gamingPresetBtn = document.getElementById('gamingBtn');
                    const workPresetBtn = document.getElementById('workPresetBtn');  // Ensure this element exists!
                    const presetAddNew = document.getElementById('presetAddNew');
                    const gamingPresets = document.getElementById('gamingPresets');
                    const workPresets = document.getElementById('workPresets');
                    const mode = response.mode;
    
                    if (mode == 4) {
                        showWorkPresets();
                    } else {
                        showGamingPresets();
                    }
    
                    function showGamingPresets() {
                        // if (!gamingPresets || !workPresets || !gamingPresetBtn || !workPresetBtn || !presetAddNew) {
                        //     console.error("One or more preset elements are missing in the DOM.");
                        //     return;
                        // }
                        gamingPresets.style.display = 'block';
                        workPresets.style.display = 'none';
                        gamingPresetBtn.classList.add('active');
                        workPresetBtn.classList.remove('active');
                        if (presetAddNew.parentElement) {
                            presetAddNew.parentElement.style.pointerEvents = 'auto';
                        }
                        presetAddNew.style.opacity = '1';
                    }
    
                    function showWorkPresets() {
                        if (!gamingPresets || !workPresets || !gamingPresetBtn || !workPresetBtn || !presetAddNew) {
                            console.error("One or more preset elements are missing in the DOM.");
                            return;
                        }
                        gamingPresets.style.display = 'none';
                        workPresets.style.display = 'block';
                        gamingPresetBtn.classList.remove('active');
                        workPresetBtn.classList.add('active');
                        if (presetAddNew.parentElement) {
                            presetAddNew.parentElement.style.pointerEvents = 'none';
                        }
                        presetAddNew.style.opacity = '0';
                    }
                }
            },
            error: function (xhr, status, error) {
                console.error("Error fetching request_mob status:", error);
            }
        });
    }
    
    // Poll every 2 seconds (2000 ms)
    setInterval(updateRequestMob, 2000);
    
    /* --------- Handling Allow/Deny Button Clicks --------- */
    function sendResponse(responseValue) {
        $.ajax({
            url: NOTIFY_AJAX_URL, // Use the same URL or a different one if needed
            type: "POST",
            data: {
                response: responseValue
            },
            success: function (data) {
                //console.log("Server response:", data.result);
                $("#requestAlert").hide();
            },
            error: function (xhr, status, error) {
                console.error("Error sending button response:", error);
            }
        });
    }

    // Attach event listeners to the alert buttons.
    $("#allowButton").on("click", function () {        
        sendResponse("allow");
        $("#requestAlert").addClass("d-none").css("display", "flex");
        setTimeout(function() {
            window.location.href = logout;
        }, 500);
    });

    $("#denyButton").on("click", function () {
        sendResponse("deny");
        //$("#requestAlert").addClass("d-none").css("display", "flex");
    });
});

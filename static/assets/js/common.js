// Example starter JavaScript for disabling form submissions if there are invalid fields
(function () {
    'use strict'

    // Fetch all the forms we want to apply custom Bootstrap validation styles to
    var forms = document.querySelectorAll('.needs-validation')

    // Loop over them and prevent submission
    Array.prototype.slice.call(forms)
        .forEach(function (form) {
            form.addEventListener('submit', function (event) {
                if (!form.checkValidity()) {
                    event.preventDefault()
                    event.stopPropagation()
                }

                form.classList.add('was-validated')
            }, false)
        })
})()


//function to show hide password start

function togglePassword(e) {
    let eye = e.target;
    let passInput = $(eye).closest('.input-group').find('input')[0];
    if (passInput.type === "password") {
        passInput.type = "text";
        e.target.src = "assets/images/eye-icon.svg";
    } else {
        passInput.type = "password";
        e.target.src = "assets/images/eyeHide-icon.svg";
    }
}


//function to show hide password end

//function to hide alert on clicking on cross . start

$(function() {
    $(document).on('click', '.alert-close', function() {
        $(this).parent().hide();
    })
});

const points = document.querySelectorAll('.range-point');

  points.forEach(point => {
    point.addEventListener('click', function() {
      // Remove the background and border from all points first
      points.forEach(p => {
        p.style.backgroundColor = '';
        p.style.border = '';
      });

      // Apply the new styles to the clicked point
      this.style.backgroundColor = '#7B46FF';
      this.style.border = '2px solid white';
    });
  });

//function to hide alert on clicking on cross. end


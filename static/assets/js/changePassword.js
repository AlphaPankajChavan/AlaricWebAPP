//password matching validation start

document.getElementById('changePassForm').addEventListener('submit', function (event) {
    if (!event.target.checkValidity()) {
        return; // If the form is not valid, let default browser validation handle it
    }

    event.preventDefault(); // Prevent form submission
    event.stopPropagation();

    const newPassword = $('#newPass').val();
    const confirmPass = $('#confirmPass').val();
    const confirmPassInput = document.getElementById('confirmPass');

    if (newPassword !== confirmPass) {
        // Display an error message for password mismatch
        const errorMessage = document.createElement('div');
        errorMessage.className = 'invalid-feedback text-danger';
        errorMessage.textContent = 'Passwords do not match';

        confirmPassInput.classList.add('is-invalid'); // Add 'is-invalid' class for Bootstrap validation style

        // Remove previous error messages if present
        const previousErrorMessage = confirmPassInput.parentNode.querySelector('.invalid-feedback');
        if (previousErrorMessage) {
            confirmPassInput.parentNode.removeChild(previousErrorMessage);
        }

        // Append the "Passwords do not match" message
        confirmPassInput.parentNode.appendChild(errorMessage);
    } else {
        // If passwords match, remove any previous error messages and classes
        const previousErrorMessage = confirmPassInput.parentNode.querySelector('.invalid-feedback');
        if (previousErrorMessage) {
            confirmPassInput.parentNode.removeChild(previousErrorMessage);
        }
        confirmPassInput.classList.remove('is-invalid');
        // window.location.href='home.html';
    }

    event.target.classList.add('was-validated'); // Add 'was-validated' class to trigger validation styles
}, false);

//password matching validation end
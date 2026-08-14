$(document).ready(function () {

    //Image cropping section start
    let croppieInstance = null;
    function handlePhotoUpload() {
        $("#photo-upload").on("input", function (e) {
            if (e.target.files[0]) {
                $('#profileModal').modal('hide');
                $('#editImgModal').modal('show');
            }
        });
        $('#photo-upload').on('change', function (event) {
            const file = event.target.files[0];
            const reader = new FileReader();

            reader.onload = function () {
                const image = new Image();
                image.src = reader.result;

                $('#croppie-container').html(image);
                $('#croppie-container').show();

                croppieInstance = new Croppie(image, {
                    viewport: { width: 305, height: 300, type: 'circle' },
                    boundary: { width: 425, height: 420 },
                    showZoomer: false,
                    enableOrientation: true,
                });

                croppieInstance.bind({
                    url: reader.result,
                    zoom: 0
                });
            };

            if (file) {
                reader.readAsDataURL(file);
            }
        });

        $('#confirm-button').click(function () {
            croppieInstance.result('base64').then(function (croppedImage) {
                localStorage.setItem('croppedImage', croppedImage);
                $('#profilePic').attr('src', localStorage.getItem('croppedImage'));
                $('#profilePic').css('border', 'none');
                $('#exclamation-mark').hide();
                $('#editImgModal').modal('hide');
                base64_g = localStorage.getItem('croppedImage');
                $('#base64Input').val(base64_g);
            });
        });
    }

    handlePhotoUpload();
});

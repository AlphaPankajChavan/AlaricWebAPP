

"""
CameraControl Module

This module provides the CameraControl class, which runs as
a thread to handle camera-based object detection
and background calibration using OpenCV. The class detects objects within a
defined ROI by comparing live frames to calibrated background images in both color and edge space.

Classes:
    CameraControl: A threaded class for camera input handling, calibration, and object detection.

Dependencies:
    - OpenCV (cv2)
    - NumPy
    - threading
    - os, time
    - global_var: A custom module with shared control flags and status indicators
"""
import os
from threading import Thread
import subprocess
from time import sleep
import time
from datetime import datetime
import cv2
import numpy as np
from . import global_var


# Define constants
VERSION = "1.1.1"
TOTAL_FRAMES = 20                       # Number of frames to be processed
LARGE_OBJECT_AREA_THRESHOLD = 3000      # Threshold area in pixel for checking large object
LARGE_OBJECT_REQUIRED_COUNT = 5         # How many frames should we look for large object
IOU_THRESHOLD = 0.3
CENTER_DIST_THRESHOLD = 25              # Centre distance threshold between two object's box


class CameraControl(Thread):
    """
    A threaded class to handle camera-based object detection and background calibration.

    Attributes:
        logger (logging.Logger): Logger for recording events and errors.
        bg_color_path (str): File path to save the masked color image of the background.
        bg_edges_path (str): File path to save the masked edge image of the background.
        image_path (str): Directory path for saving intermediate and debug images.
        camera_path (str): Path to the camera device.
    """


    def __init__(self, logger):
        """
        Initialize the CameraControl thread and set up necessary paths and state.

        Args:
            logger (logging.Logger): Logger instance used for logging status and error messages.

        Attributes:
            camera_path (str): Path to the camera device.
            bg_color_path (str): File path for saving the background color image.
            bg_edges_path (str): File path for saving the background edge image.
            bg_normalized (str): File path for saving the normalized image.
            bg_full_image (str): File path for saving the full raw frame
            image_path (str): Directory path for storing temporary captured images.
            last_camera_connected (bool or None): Tracks last known camera connection state.
        """
        super().__init__()
        self.logger = logger
        self.camera_path = '/dev/camera'
        self.bg_color_path = "/home/linaro/background_color.tiff"
        self.bg_edges_path = "/home/linaro/background_edges.tiff"
        self.bg_normalized = "/home/linaro/bg_normalized.tiff"
        self.image_path = "/home/linaro/camera_images/"
        self.current_attempt_path = ""
        self.calibrated_image_path = ""
        self.detection_image_path = ""
        self.last_camera_connected = None
        os.makedirs(self.image_path, exist_ok=True)



    def run(self):
        """
        Entry point for the camera control thread.

        Continuously monitors global control flags for obstacle detection or calibration requests.
        When a flag is set, the method attempts to open the camera device and either:
          - Run object detection if `global_var.check_obstacle_camera` is set.
          - Run background calibration if `global_var.calibrate_camera` is set.

        It handles various camera connection states and logs appropriate errors or success messages.

        Behavior:
            - If the camera is not connected, logs error "CM01".
            - If frame capture fails during calibration, logs error "CM03".
            - If any unexpected error occurs in the thread, logs error "CM00".
            - If camera initialization fails, handles via `_handle_camera_error()`.

        Side Effects:
            - Logs system status and camera errors.
            - Modifies global flags: `camera_error`, `check_obstacle_camera`, `calibrate_camera`.
            - Calls methods: `detect_objects`, `calibrate_background`, `_cleanup_image_directory`,
                              and `_handle_camera_error`.

        Notes:
            - The method runs indefinitely in a loop with sleep intervals when idle.
            - Requires global flags to be externally managed (by global_var.py module).
    """

        self.logger.info("CameraControl thread has started now")

        # Define ROI polygon
        roi_polygon = [
            (151, 74), (158, 75), (174, 76), (184, 76), (187, 75), (189, 70),
            (200, 69), (237, 72), (285, 74), (353, 80), (407, 86), (482, 95),
            (541, 104), (566, 106), (585, 110), (595, 113),(596, 117), (595, 126),
            (593, 134), (590, 138), (591, 164), (591, 199), (590, 231), (588, 280),
            (588, 300), (591, 307), (589, 321), (588, 325), (582, 327),
            (559, 330), (533, 335), (474, 342), (403, 349), (326, 355), (259, 358),
            (206, 358), (180, 359), (179, 355), (177, 352), (166, 352),
            (148, 352), (147, 339), (147, 326), (152, 325), (153, 305), (152, 261),
            (151, 207), (154, 162), (155, 134), (155, 113), (156, 101),
            (153, 98), (151, 97), (150, 83),(152, 76), (152, 74), (157, 76) ]


        while True:
            try:
                # Check if the path exists and camera is detected by OS
                if os.path.exists(self.camera_path):
                    if self.last_camera_connected is not True:
                        self.logger.info("Camera is connected.")
                        print("Camera is connected.")
                        self.last_camera_connected = True
                        global_var.camera_error= 0          # Reset flag for camera not connected

                    # If Detection flag is set
                    if global_var.check_obstacle_camera == 1:
                        self.handle_object_detection(roi_polygon)

                    # If Calibration flag is set
                    elif global_var.calibrate_camera == 1:
                        self.handle_camera_calibration(roi_polygon)
                else:
                    if self.last_camera_connected is not False:         # Only log if state changed
                        self.logger.error("CM01 : Camera is not connected. Please connect Camera")
                        print("CM01: Camera is not connected. Please connect the Camera")
                        self.last_camera_connected = False
                    global_var.camera_error = "CM01"                   # Flag CM01 error
                    # global_var.check_obstacle_camera = 0             # can be reset from firmware

                    # If no action is taken, just wait
                if not (global_var.check_obstacle_camera == 1 or global_var.calibrate_camera == 1):
                    time.sleep(0.5)

            except Exception as e:
                self.logger.error("CM00: Some error occurred in camera thread", {e},exc_info=True)
                global_var.camera_error = "CM00"               # General error - something is wrong
                # global_var.check_obstacle_camera = 0         # can be reset from firmware
                time.sleep(0.5)



    def handle_camera_calibration(self, roi_polygon):

        """
            Perform the camera calibration process using the provided region of interest (ROI).

            This method attempts to find the camera device and run the calibration routine.
            If the camera device is not found, it handles the error accordingly.
            Upon successful calibration, it resets the calibration flag; otherwise,
            it logs and sets an error flag for calibration failure.

            Args:
                roi_polygon (Any): The region of interest polygon used for calibration.

            Returns:
                None

            Side Effects:
                Modifies `global_var.calibrate_camera` and `global_var.camera_error`.
        """

        self.logger.info("Camera Calibration Process Started....")
        print("Camera Calibration Process Started....")

        cap = self.find_camera_device()
        if not cap:
            self._handle_camera_error("calibration")
            return
        try:
            success = self.calibrate_background(cap, roi_polygon)
            if success:
                self.logger.info("Calibration successfully done.")
                print("Calibration successfully done.")
            else:
                self.logger.error("CM03: Calibration process failed due to frame read issue !!!")
                print("CM03: Calibration process failed due to frame read issue !!!")
                global_var.camera_error = "CM03"
        finally:
            global_var.calibrate_camera = 0
            cap.release()

    def calibrate_background(self, cap, roi_polygon)-> bool:
        """
        Calibrate the background using a captured frame from the camera.

        Captures a frame from the provided camera object, applies ROI-based masking,
        and saves both a color image and a normalized edge-detected grayscale image.
        These are used as references for background subtraction.

        Args:
            cap (cv2.VideoCapture): An open camera capture object.
            roi_polygon (list, optional): List of (x, y) tuples defining the region of
                                          interest (ROI) polygon. If None, the entire frame is used.

        Returns:
            bool: True if calibration succeeds and the images are saved; False if
            frame capture fails.

        Side Effects:
            - Saves background color and edge images to `self.bg_color_path`
              and `self.bg_edges_path`.
            - Optionally logs and prints calibration status.
        """

        self.logger.info("Calibrating Color and Edge images now....")
        print("Calibrating Color and Edge images now....")

        ret, frame = cap.read()
        if not ret:
            self.logger.error("Could not read frame during calibration... Please check Camera")
            print("Could not read frame during calibration... Please check Camera")
            return False    # Return and define error - "CM03-Could not read the frame from Camera"

        # If frame read, then continue processing and saving images
        # Create an ROI mask
        mask = np.zeros(frame.shape[:2], dtype=np.uint8)                     # Single mask for both
        # The mask now has white inside the ROI and black elsewhere.
        cv2.fillPoly(mask, [np.array(roi_polygon, dtype=np.int32)], 255)

        self.process_calibration_color_image(frame, mask)
        self.process_calibration_gray_image(frame, mask)

        # log saving message and return
        self.logger.info(f"Calibration complete. Images Saved to:\n  "
                         f"{self.bg_color_path}\n  {self.bg_edges_path}")
        print(f"Calibration complete. Images Saved to:\n  "
              f"{self.bg_color_path}\n  {self.bg_edges_path}")
        return True

    def process_calibration_color_image(self, frame, mask):
        """
        Apply ROI mask to color frame and save the result.

        Args:
            frame (np.ndarray): Original color frame.
            mask (np.ndarray): Binary mask for ROI.

        Side Effects:
            Saves masked color image and full frame to disk.
        """

        # Apply the ROI mask to the color frame
        masked_color_frame = cv2.bitwise_and(frame, frame, mask=mask)

        # Saved the applied ROI color image on SBC file system
        cv2.imwrite(self.bg_color_path, masked_color_frame)
        # np.save(self.bg_color_path, masked_color_frame)

        # Save full image for roi purpose
        # cv2.imwrite(self.bg_full_image, frame)

    def process_calibration_gray_image(self, frame, mask):
        """
        Process the grayscale image for background calibration and save edge image.

        Args:
            frame (np.ndarray): Original color frame.
            mask (np.ndarray): Binary mask for ROI.

        Side Effects:
            Saves normalized grayscale image and edge-detected image to disk.
        """

        # Converting live frame to Gray
        gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Apply the same mask to the grayscale frame
        masked_frame_gray = cv2.bitwise_and(gray_frame, gray_frame, mask=mask)

        # Apply Gaussian Blur to reduce noise first and then apply canny
        blurred = cv2.GaussianBlur(masked_frame_gray, (3, 3), 0)

        # Avoid division by zero
        blur = blurred.astype(np.float32) + 1e-5
        gray = masked_frame_gray.astype(np.float32)

        # === Normalize by Division ===
        # normalized = gray / blur
        normalized = np.clip(gray / blur, 0, 10)
        normalized = cv2.normalize(normalized, None, 30, 200, cv2.NORM_MINMAX)

        # Convert the normalized image to uint8 before applying Canny
        normalized = normalized.astype(np.uint8)
        # Save normalized image on SBC file system
        cv2.imwrite(self.bg_normalized, normalized)

        # Automatically calculate canny lower and upper values
        median = np.median(normalized)
        lower = max(50, int(0.7 * median))
        upper = min(200, int(1.3 * median))
        canny_grey_frame = cv2.Canny(normalized, lower, upper)

        # Optional: Dilate edges to make them more solid
        kernel = np.ones((3, 3), np.uint8)
        solid_edges = cv2.dilate(canny_grey_frame, kernel, iterations=1)

        # Save the applied ROI Edge image on SBC file system
        cv2.imwrite(self.bg_edges_path, solid_edges)
        # np.save(self.bg_edges_path, solid_edges)




    def handle_object_detection(self, roi_polygon):

        """
            Perform object detection using the camera within the specified region of interest (ROI).

            This method cleans up the image directory, attempts to find the camera device,
            and runs the object detection routine. If the camera device is not found,
            it handles the error accordingly. After detection, it resets the detection flag
            and releases the camera resource.

            Args:
                roi_polygon (Any): The region of interest polygon used for object detection.

            Returns:
                None

            Side Effects:
                Modifies `global_var.check_obstacle_camera`.
        """

        # White preset turning ON/OFF is handle in firmware code
        try:
            self._handle_directory_creation()
        except RuntimeError as e:
            self.logger.error(f"Object detection aborted due to folder creation error: {e}")
            return

        cap = self.find_camera_device()
        if not cap:
            self._handle_camera_error("object detection")
            return
        try:
            try:
                self.detect_objects(cap, roi_polygon)
            except Exception as e:
                self.logger.error(f"Exception during object detection: {e}", exc_info=True)
        finally:
            global_var.check_obstacle_camera = 0
            cap.release()

    def detect_objects(self, cap, roi_polygon):
        """
        Detect objects in a video stream by comparing live camera frames against
        pre-calibrated background images using both color and edge-based detection
        methods, followed by contour analysis and consistency checks.

        This method reads `TOTAL_FRAMES` frames from a live camera feed, processes
        each frame within the defined region of interest (ROI), and applies a
        series of image processing techniques to detect moving or newly introduced
        objects. It detects both color and edge-based changes and uses contour
        detection with consistency logic to ensure robust object detection.

        Args:
            cap (cv2.VideoCapture): Open camera capture object for live video feed.
            roi_polygon (list): A list of (x, y) coordinate tuples defining the
                region of interest (ROI) polygon.

        Returns:
            None

        Side Effects:
        - Modifies `global_var.obstacle_present_camera` (set to 0 or 1)
        - Modifies `global_var.camera_error` (e.g., "CM03", "CM04")
        - Writes intermediate and final image files to `self.image_path`
        - Logs processing steps using `self.logger`
        :param cap:
        :param roi_polygon:
        :return:

        """

        self.logger.info("Object Detection Process Started now....")
        start_time1 = time.time()

        # Read calibrated color and edge images first
        calibrated_color_image = cv2.imread(self.bg_color_path, cv2.IMREAD_UNCHANGED)
        # calibrated_color_image = np.load(self.bg_color_path)
        calibrated_edge_image = cv2.imread(self.bg_edges_path, cv2.IMREAD_UNCHANGED)
        # calibrated_edge_image = np.load(self.bg_edges_path)

        # Also save this into debug folder structure
        cv2.imwrite(os.path.join(self.calibrated_image_path, "calibrated_color.jpg"),
                    calibrated_color_image)
        cv2.imwrite(os.path.join(self.calibrated_image_path, "calibrated_edges.jpg"),
                    calibrated_edge_image)


        # if no calibrated images found/read on SBC, then declare error
        # (ask user to re-calibrate) and return
        if calibrated_color_image is None or calibrated_edge_image is None:
            self.logger.error("CM04: Calibrated Background images not found. "
                              "Run calibration first.")
            print("CM04: Calibrated Background images not found. Run calibration first.")
            global_var.camera_error = "CM04"  # "CM04 - Calibration images not found"
            return

        # Create ROI mask
        roi_mask = np.zeros(calibrated_color_image.shape[:2], dtype=np.uint8)
        cv2.fillPoly(roi_mask, [np.array(roi_polygon, dtype=np.int32)], 255)

        # Declare all the necessary variable
        frames_read = 0                         # Initialize a counter for successfully read frames
        large_object_consistency = 0            # Counter variable for large object
        tracked_boxes_color = []                # list for tracking object positions for color
        tracked_boxes_edge = []                 # list for tracking object positions for edge

        # Process each frame on by one till 20 frames
        for frame_count in range(TOTAL_FRAMES):
            # Check if sensor detected any object before camera, then stop camera thread
            if global_var.OBSTACLE_PRESENT_SENSOR == 1:
                self.logger.info("Stopping Camera thread - sensor has detected object(s) !!! ")
                print("Stopping Camera thread - sensor has detected object(s) !!! ")
                return

            start_time = time.time()
            ret, frame = cap.read()
            end = time.time() - start_time
            print(f"[Frame {frame_count + 1}] Single frame read time: {end:.4f} seconds")

            # If camera could not read a frame, then continue reading next frame
            if not ret:
                self.logger.error("CM03: Could not read frame during object detection, "
                                  "detection stopped!!!")
                print("CM03: Could not read frame during object detection, detection stopped!!!")
                # continue
                global_var.camera_error = "CM03"
                return

            # if frame read successfully, then continue processing for object detection
            frames_read += 1


        # GREY IMAGE PROCESSING AND SAVING
            # Convert current frame to grayscale
            gray_current_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            # Apply the same mask to the grayscale frame
            current_gray_masked_frame = cv2.bitwise_and(gray_current_frame, roi_mask)

            # Apply Gaussian Blur to reduce noise first and then apply canny
            blurr_current_gray_frame = cv2.GaussianBlur(current_gray_masked_frame, (3, 3),
                                                        0)

            # Avoid division by zero
            blurred_32 = blurr_current_gray_frame.astype(np.float32) + 1e-5
            gray_32 = current_gray_masked_frame.astype(np.float32)

            # === Normalize by Division ===
            normalized = np.clip(gray_32 / blurred_32, 0, 10)
            normalized = cv2.normalize(normalized, None, 30, 200, cv2.NORM_MINMAX)

            # Convert the normalized image to uint8 before applying Canny
            normalized = normalized.astype(np.uint8)
            # save normalized frame for debug purpose
            normalized_save = os.path.join(self.detection_image_path,
                                           f"normalized_save_{frame_count:04d}.jpg")
            cv2.imwrite(normalized_save, normalized)

            # Apply canny edge detection on normalized
            median = np.median(normalized)
            lower = max(50, int(0.7 * median))
            upper = min(200, int(1.3 * median))
            canny_grey_frame = cv2.Canny(normalized, lower, upper)
            # save the canny image
            canny_save = os.path.join(self.detection_image_path,
                                      f"canny_save_{frame_count:04d}.jpg")
            cv2.imwrite(canny_save, canny_grey_frame)
            # Dilate edges to make them more solid
            kernel = np.ones((3, 3), np.uint8)
            solid_current_edges_frame = cv2.dilate(canny_grey_frame, kernel, iterations=1)
            # save the Dilated edges
            solid_save = os.path.join(self.detection_image_path,
                                      f"solid_save_{frame_count:04d}.jpg")
            cv2.imwrite(solid_save, solid_current_edges_frame)

            # Calculate the difference in calibrated image and live current frame
            edge_differance = cv2.absdiff(calibrated_edge_image, solid_current_edges_frame)

            # Threshold mask coz contour detected will be good if we have this
            _, edge_binary_mask = cv2.threshold(edge_differance, 0, 255,
                                                cv2.THRESH_BINARY + cv2.THRESH_OTSU)

            # this limits contour detection within RIO only
            edge_binary_mask = cv2.bitwise_and(edge_binary_mask, roi_mask)
            diff_save = os.path.join(self.detection_image_path,
                                     f"edge_binary_mask_{frame_count:04d}.jpg")
            cv2.imwrite(diff_save, edge_binary_mask)



        # COLOR IMAGE PROCESSING AND SAVING
            _, edge_pixel_mask = cv2.threshold(solid_current_edges_frame, 0, 255,
                                               cv2.THRESH_BINARY + cv2.THRESH_OTSU)

            # 1. Apply Gaussian Blur to reduce noise
            blur_reference_image = cv2.GaussianBlur(calibrated_color_image, (3, 3), 0)
            blur_current_frame = cv2.GaussianBlur(frame, (3, 3), 0)

            cv2.imwrite(os.path.join(self.detection_image_path,
                            f"calibrated_color_blur_{frame_count:04d}.jpg"), blur_reference_image)
            cv2.imwrite(os.path.join(self.detection_image_path,
                                    f"live_color_blur_{frame_count:04d}.jpg"), blur_current_frame)

            # 2. Convert both to Lab (better separation of light vs color)
            ref_lab = cv2.cvtColor(blur_reference_image, cv2.COLOR_BGR2Lab).astype(np.float32)
            cur_lab = cv2.cvtColor(blur_current_frame, cv2.COLOR_BGR2Lab).astype(np.float32)

            # 3. Extract only 'a' and 'b' channels (ignores lightness)
            ref_ab = ref_lab[:, :, 1:3]
            cur_ab = cur_lab[:, :, 1:3]

            # 4. Compute Euclidean color difference (per pixel)
            diff_ab = np.linalg.norm(ref_ab - cur_ab, axis=2).astype(np.uint8)

            # 5. Mask using strong edges to localize color diff
            masked_diff = cv2.bitwise_and(diff_ab, diff_ab, mask=edge_pixel_mask)
            cv2.imwrite(os.path.join(self.detection_image_path,
                                     f"color_diff_save_{frame_count:04d}.jpg"), masked_diff)

            # 6. Compute mean color difference (optional)
            mean_diff = np.mean(masked_diff[masked_diff > 0])
            # fallback minimum to avoid false positives
            adaptive_thresh = max(15, int(mean_diff * 1.5))

            # 7. Apply threshold
            _, binary_mask = cv2.threshold(masked_diff, adaptive_thresh,
                                           255, cv2.THRESH_BINARY)

            # 8. Apply ROI mask to limit to working area
            binary_mask = cv2.bitwise_and(binary_mask, roi_mask)
            cv2.imwrite(os.path.join(self.detection_image_path,
                                     f"color_binary_mask_{frame_count:04d}.jpg"), binary_mask)

            # Find contours on both color and edge
            contours_color, _ = cv2.findContours(binary_mask, cv2.RETR_EXTERNAL,
                                                 cv2.CHAIN_APPROX_SIMPLE)
            contours_grey, _ = cv2.findContours(edge_binary_mask, cv2.RETR_EXTERNAL,
                                                cv2.CHAIN_APPROX_SIMPLE)


            # Draw bounding boxes around detected color objects
            valid_centers = []
            for contour in contours_color:
                if cv2.contourArea(contour) > 100:  # Ignore small noise
                    print(f"[Color Contour] Area: {cv2.contourArea(contour):.2f}")
                    x, y, w, h = cv2.boundingRect(contour)
                    cv2.rectangle(frame, (x, y), (x + w, y + h), (255, 0, 0), 2)
                    center_x = x + w // 2
                    center_y = y + h // 2
                    valid_centers.append(((center_x, center_y), "color"))

            # Draw bounding boxes around detected gray objects
            for contour in contours_grey:
                # Track large object presence
                if cv2.contourArea(contour) > LARGE_OBJECT_AREA_THRESHOLD:
                    x, y, w, h = cv2.boundingRect(contour)
                    cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                    print(f"[large edge Contour] Area: {cv2.contourArea(contour):.2f}")
                    large_object_consistency += 1
                elif cv2.contourArea(contour) > 100:  # Ignore small noise
                    print(f"[edge Contour] Area: {cv2.contourArea(contour):.2f}")
                    x, y, w, h = cv2.boundingRect(contour)
                    cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                    center_x = x + w // 2
                    center_y = y + h // 2
                    valid_centers.append(((center_x, center_y), "edge"))

            print(f"large Object: {large_object_consistency}")
            print( f"Frame {frame_count + 1}/{TOTAL_FRAMES}: {'Contour detected' if valid_centers else 'No Contour detected'}")

            # If large object is detected for more than 5 frames, stop, and return
            if large_object_consistency >= LARGE_OBJECT_REQUIRED_COUNT:
                print(f"Large object detected consistently over {LARGE_OBJECT_REQUIRED_COUNT} "
                      f"frames. Stopping early.")            # delete this later on
                global_var.obstacle_present_camera = 1
                return

            # Track Multiple Close Centers Separately so real object and false
            # detection box have separate count
            # Store box positions and counts
            for new_entry, source_type in valid_centers:
                # Get full box from center
                (center_x, center_y) = new_entry
                width, height = 40, 40
                new_box = (center_x - width // 2, center_y - height // 2, center_x + width // 2,
                           center_y + height // 2)

                if source_type == "color":
                    matched = False
                    for i, (existing_box, count) in enumerate(tracked_boxes_color):
                        iou = calculate_iou(existing_box, new_box)
                        if iou > IOU_THRESHOLD:
                            tracked_boxes_color[i] = (existing_box, count + 1)
                            matched = True
                            break
                        # Optional fallback to center distance
                        ex_center_x = (existing_box[0] + existing_box[2]) // 2
                        ex_center_y = (existing_box[1] + existing_box[3]) // 2
                        dist = np.linalg.norm(np.array([ex_center_x, ex_center_y]) -
                                              np.array([center_x, center_y]))
                        if dist < CENTER_DIST_THRESHOLD:
                            tracked_boxes_color[i] = (existing_box, count + 1)
                            matched = True
                            break
                    if not matched:
                        tracked_boxes_color.append((new_box, 1))

                elif source_type == "edge":
                    matched = False
                    for i, (existing_box, count) in enumerate(tracked_boxes_edge):
                        iou = calculate_iou(existing_box, new_box)
                        if iou > IOU_THRESHOLD:
                            tracked_boxes_edge[i] = (existing_box, count + 1)
                            matched = True
                            break
                        # Optional fallback to center distance
                        ex_center_x = (existing_box[0] + existing_box[2]) // 2
                        ex_center_y = (existing_box[1] + existing_box[3]) // 2
                        dist = np.linalg.norm(np.array([ex_center_x, ex_center_y]) -
                                              np.array([center_x, center_y]))
                        if dist < CENTER_DIST_THRESHOLD:
                            tracked_boxes_edge[i] = (existing_box, count + 1)
                            matched = True
                            break
                    if not matched:
                        tracked_boxes_edge.append((new_box, 1))

            # Save detected object frame on SBC file system
            detected_object = os.path.join(self.detection_image_path,
                                           f"detected_object_{frame_count:04d}.jpg")

            cv2.imwrite(detected_object, frame)

            processing_end = time.time() - start_time
            print(f"[Frame {frame_count + 1}] Single frame process time: "
                  f"{processing_end:.4f} seconds")

            sleep(0.01)                 # wait some time to process next frame




        # END OF FOR LOOP AND PROCESSING
        print("Tracked color boxes (with counts):", tracked_boxes_color)
        print("Tracked edge boxes (with counts):", tracked_boxes_edge)
        self.logger.info(f"Tracked color boxes: {tracked_boxes_color}")
        self.logger.info(f"Tracked edge boxes: {tracked_boxes_edge}")

        # If no frames were read at all then declare error "CM03" and return
        if frames_read == 0:
            self.logger.error("CM03: No frames were read from the camera at all, "
                              "please check camera")
            print("CM03: No frames were read from the camera at all, please check camera")
            global_var.camera_error = "CM03"  # "CM03-Could not read the frame from Camera at all"
            return

        # Final Decision on 95 of total frames processed/read
        # consistency_threshold = int(TOTAL_FRAMES * 0.95)  # e.g., 95% of total frames
        consistency_threshold = int(frames_read * 0.85)  # e.g., 95% of read frames

        consistent_color_objects = sum(1 for _, count in tracked_boxes_color
                                       if count >= consistency_threshold)
        consistent_edge_objects = sum(1 for _, count in tracked_boxes_edge
                                      if count >= consistency_threshold)
        consistent_objects = consistent_color_objects + consistent_edge_objects

        print(f"Consistent objects detected: {consistent_objects}")
        print(f"Consistent color objects detected: {consistent_color_objects}")
        print(f"Consistent edge objects detected: {consistent_edge_objects}")


        # @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
        # Draw pink and cyn rectangles for consistently detected objects
        for box, count in tracked_boxes_color:
            if count >= consistency_threshold:
                x1, y1, x2, y2 = box
                cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 255), 2)
                cv2.putText(frame, 'color_detected', (x1, y1 - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5,(255, 0, 255), 2)

        for box, count in tracked_boxes_edge:
            if count >= consistency_threshold:
                x1, y1, x2, y2 = box
                cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 255, 0), 2)
                cv2.putText(frame, 'edge', (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX,
                            0.5,(255, 255, 0), 2)

        final_output_path = os.path.join(self.detection_image_path,
                                         "final_consistent_detections.jpg")
        cv2.imwrite(final_output_path, frame)

        # @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@

        # if consistent objects are more than zero, then declare "object is detected
        if consistent_objects > 0:
            print("OBJECT DETECTED CONSISTENTLY !!!")
            self.logger.info("OBJECT DETECTED!")
            global_var.obstacle_present_camera = 1
        # No objected detected at all
        else:
            print("NO OBJECT DETECTED!")
            self.logger.info("NO OBJECT DETECTED!")
            global_var.obstacle_present_camera = 0

        end = time.time() - start_time1
        print(f"total time taken:{end}")




    def _load_calibrated_images(self):
        pass



    def find_camera_device(self):
        """
        Tries to find a camera supporting YUYV 640x480 @ 30fps.
        If not found, tries next best YUYV (lower res/fps), then MJPG as fallback.

        Returns:
            cv2.VideoCapture or None
        """
        video_devices = sorted(
            [f"/dev/{d}" for d in os.listdir('/dev') if d.startswith('video') and d[5:].isdigit()],
            key=lambda x: int(x.replace('/dev/video', ''))
        )

        preferred_formats = [
            ('YUYV', 640, 480, 30),
            ('YUYV', 1280, 720, 10),
            ('YUYV', 1920, 1080, 5),
            ('MJPG', 640, 480, 30),  # fallback: lossy
        ]

        for device in video_devices:
            try:
                output = subprocess.check_output(
                    ['v4l2-ctl', '--device=' + device, '--list-formats-ext'],
                    stderr=subprocess.DEVNULL, text=True
                )
            except subprocess.CalledProcessError:
                continue
            except Exception as e:
                self.logger.warning(f"Unexpected error checking {device}: {e}")
                continue

            for fmt, w, h, fps in preferred_formats:
                if fmt in output and f"{w}x{h}" in output:
                    self.logger.info(f"Trying {fmt} {w}x{h}@{fps} on {device}")
                    cap = cv2.VideoCapture(device, cv2.CAP_V4L2)
                    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*fmt))
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
                    cap.set(cv2.CAP_PROP_FPS, fps)

                    if cap.isOpened():
                        ret, frame = cap.read()
                        if ret and frame is not None:
                            self.logger.info(f"Camera opened on {device} with {fmt} "
                                             f"at {w}x{h} @ {fps}fps")
                            return cap
                        self.logger.warning(f"Camera on {device} opened but no valid frame read.")
                    cap.release()

        self.logger.error("No usable camera device found with preferred formats.")
        return None

    def _handle_camera_error(self, context):
        """
        Handle errors occurring during camera operations.

        Logs an error message and sets appropriate global variables based on the
        context in which the camera failure occurred.

        Args:
            context (str): The operation context where the camera error happened.
                           Expected values are "object detection" or "calibration".

        Side Effects:
            - Sets `global_var.camera_error` to "CM02".
            - Updates `global_var.check_obstacle_camera` or `global_var.calibrate_camera`.
            - Pauses execution for 1 second.
        """

        self.logger.error(f"Camera connected but failed during {context}.")
        if context == "object detection":
            # "CM02 - Camera connected but failed to initialize/open"
            global_var.camera_error = "CM02"
            global_var.check_obstacle_camera = 0
        elif context == "calibration":
            global_var.camera_error = "CM02"
            global_var.calibrate_camera = 0
        time.sleep(1)

    def _handle_directory_creation(self):
        """
        Creates a structured directory for saving images:
        - Main folder with date and version.
        - Subfolder attemptX with:
            - Calibrated_images/
            - Detection_images/
        """


        try:
            today = datetime.now().strftime("%d %B")  # e.g., "30 July"
            base_folder_name = f"{today}_{VERSION}"
            base_path = os.path.join(self.image_path, base_folder_name)
            os.makedirs(base_path, exist_ok=True)

            # Find next available attempt folder
            attempt_num = 1
            while True:
                attempt_folder = f"attempt{attempt_num}"
                full_attempt_path = os.path.join(base_path, attempt_folder)
                if not os.path.exists(full_attempt_path):
                    os.makedirs(full_attempt_path)
                    break
                attempt_num += 1

            # Create subfolders
            calibrated_path = os.path.join(full_attempt_path, "Calibrated_images")
            detection_path = os.path.join(full_attempt_path, "Detection_images")
            os.makedirs(calibrated_path, exist_ok=True)
            os.makedirs(detection_path, exist_ok=True)

            # Set the paths
            self.current_attempt_path = full_attempt_path
            self.calibrated_image_path = calibrated_path
            self.detection_image_path = detection_path

            self.logger.info(f"Directory created: {full_attempt_path}")

        except Exception as e:
            self.logger.error(f"Failed to create image folders: {e}")
            raise RuntimeError(f"Directory setup failed: {e}")


def calculate_iou(box_a, box_b):
    """
    Calculate the Intersection over Union (IoU) of two bounding boxes.

    IoU is a measure used to quantify the overlap between two bounding boxes.
    It is defined as the area of overlap divided by the area of union of the boxes.

    Parameters:
        box_a (tuple or list): Bounding box in the format (x_min, y_min, x_max, y_max).
        box_b (tuple or list): Bounding box in the format (x_min, y_min, x_max, y_max).

    Returns:
        float: Intersection over Union (IoU) value between 0.0 and 1.0.

    Notes:
        A small epsilon (1e-5) is added to the denominator to prevent division by zero.
    """

    x_a = max(box_a[0], box_b[0])
    y_a = max(box_a[1], box_b[1])
    x_b = min(box_a[2], box_b[2])
    y_b = min(box_a[3], box_b[3])

    inter_area = max(0, x_b - x_a) * max(0, y_b - y_a)
    boxa_area = (box_a[2] - box_a[0]) * (box_a[3] - box_a[1])
    boxb_area = (box_b[2] - box_b[0]) * (box_b[3] - box_b[1])

    iou = inter_area / float(boxa_area + boxb_area - inter_area + 1e-5)
    return iou

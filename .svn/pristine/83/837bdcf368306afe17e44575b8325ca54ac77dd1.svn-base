echo "Generating pylint logs..."

dir="lint_logs"

if [ -d "$dir" ]; then
	echo "$dir folder already present"
else
	mkdir lint_logs
	echo "$dir folder created"
fi

pylint audio_control.py > lint_logs/audio_control.txt
echo "audio_control.py --------------------> done"

pylint bluetooth_control.py > lint_logs/bluetooth_control.txt
echo "bluetooth_control.py ----------------> done"

pylint cap_sense_keypad.py > lint_logs/cap_sense_keypad.txt
echo "cap_sense_keypad.py -----------------> done"

pylint cap_sense_keypad_write.py > lint_logs/cap_sense_keypad_write.txt
echo "cap_sense_keypad_write.py -----------> done"

pylint global_var.py > lint_logs/global_var.txt
echo "global_var.py -----------------------> done"

pylint io_expander.py > lint_logs/io_expander.txt
echo "io_expander.py ----------------------> done"

pylint leds.py > lint_logs/leds.txt
echo "leds.py -----------------------------> done"

pylint led_ultrasonic_read.py > lint_logs/led_ultrasonic_read.txt
echo "led_ultrasonic_read.py --------------> done"

pylint mobile_app.py > lint_logs/mobile_app.txt
echo "mobile_app.py -----------------------> done"

pylint motor_control.py > lint_logs/motor_control.txt
echo "motor_control.py --------------------> done"

pylint web_control.py > lint_logs/web_control.txt
echo "web_control.py ----------------------> done"

echo "All files finished !!"
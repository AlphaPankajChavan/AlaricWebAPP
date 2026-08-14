import time
import subprocess
import logging

logger = logging.getLogger(__name__)


class WifiManager:
    def __init__(self, ssid='', password='', interface='wlan0'):
        self.ssid = ssid
        self.password = password
        self.interface = interface

    def run_cmd(self, args, timeout=30):
        try:
            proc = subprocess.run(
                args,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout,
                check=False,
            )
            logger.debug('CMD=%s RC=%s OUT=%s ERR=%s', args, proc.returncode, proc.stdout.strip(), proc.stderr.strip())
            return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
        except Exception as exc:
            logger.error('Command failed: %s | %s', args, exc, exc_info=True)
            return 999, '', str(exc)

    def get_status(self):
        rc, output, _ = self.run_cmd(['nmcli', '-t', '-f', 'GENERAL.STATE,IP4.ADDRESS', 'device', 'show', self.interface], timeout=10)
        state = 'unknown'
        ip = ''
        for line in output.splitlines():
            if line.startswith('GENERAL.STATE:'):
                raw_state = line.split(':', 1)[1].strip().lower()
                if 'connected' in raw_state:
                    state = 'connected'
                elif 'connecting' in raw_state:
                    state = 'connecting'
                elif 'disconnected' in raw_state:
                    state = 'disconnected'
                else:
                    state = raw_state
            elif line.startswith('IP4.ADDRESS'):
                ip = line.split(':', 1)[1].strip().split('/', 1)[0]
        return state, ip

    def get_connected_ssid(self):
        rc, out, _ = self.run_cmd(['iwgetid', self.interface, '-r'], timeout=10)
        return out.strip()

    def delete_wifi_profiles(self):
        rc, out, _ = self.run_cmd(['nmcli', '-t', '-f', 'TYPE,UUID,NAME', 'connection', 'show'], timeout=15)
        for line in out.splitlines():
            parts = line.split(':', 2)
            if len(parts) >= 2 and parts[0] in ('802-11-wireless', 'wifi', 'wireless'):
                self.run_cmd(['nmcli', 'connection', 'delete', 'uuid', parts[1]], timeout=15)
        self.run_cmd(['nmcli', 'connection', 'reload'], timeout=15)

    def connect(self, ssid=None, password=None, delete_old=True):
        ssid = (ssid or self.ssid or '').strip()
        password = (password if password is not None else self.password) or ''
        if not ssid:
            logger.error('SSID is empty')
            return False, ''

        logger.info('Connecting to WiFi using fresh credentials: %s', ssid)
        self.run_cmd(['nmcli', 'device', 'disconnect', self.interface], timeout=15)
        if delete_old:
            self.delete_wifi_profiles()
        self.run_cmd(['nmcli', 'radio', 'wifi', 'on'], timeout=15)
        self.run_cmd(['nmcli', 'device', 'set', self.interface, 'managed', 'yes'], timeout=15)
        time.sleep(2)
        rc, _, _ = self.run_cmd(['nmcli', 'device', 'wifi', 'rescan', 'ifname', self.interface], timeout=20)
        if rc != 0:
            self.run_cmd(['nmcli', 'device', 'wifi', 'rescan'], timeout=20)
        time.sleep(2)

        cmd = ['nmcli', 'device', 'wifi', 'connect', ssid, 'ifname', self.interface]
        if password:
            cmd.extend(['password', password])
        self.run_cmd(cmd, timeout=45)
        return self.wait_for_connection(expected_ssid=ssid, retries=25, delay=2)

    def disconnect(self):
        self.run_cmd(['nmcli', 'device', 'disconnect', self.interface], timeout=15)

    def force_reconnect(self):
        logger.warning('Force reconnecting WiFi...')
        self.disconnect()
        time.sleep(2)
        if self.ssid:
            self.connect(delete_old=False)

    def hard_reset(self):
        logger.warning('Hard resetting WiFi radio...')
        self.run_cmd(['nmcli', 'radio', 'wifi', 'off'], timeout=15)
        time.sleep(3)
        self.run_cmd(['nmcli', 'radio', 'wifi', 'on'], timeout=15)
        time.sleep(5)

    def wait_for_connection(self, expected_ssid='', retries=20, delay=2):
        for i in range(retries):
            state, ip = self.get_status()
            active_ssid = self.get_connected_ssid()
            logger.debug('[WiFi Check] Try %s/%s state=%s ssid=%s ip=%s expected=%s', i + 1, retries, state, active_ssid, ip, expected_ssid)
            if ip and (not expected_ssid or active_ssid == expected_ssid):
                logger.info('WiFi connected: ssid=%s ip=%s', active_ssid, ip)
                return True, ip
            time.sleep(delay)
        return False, ''
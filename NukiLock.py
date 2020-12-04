import json
import logging
import os
import time
import configparser
import requests
from enum import Enum
from requests import HTTPError, Timeout, RequestException, ConnectionError

# LOGGER
logger = logging.getLogger('log_cerradura')
logger.setLevel(logging.DEBUG)
fh = logging.FileHandler('NukiLogs.log')
fh.setLevel(logging.DEBUG)
logger.addHandler(fh)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
fh.setFormatter(formatter)
logger.addHandler(fh)

# Configuration File
config = configparser.ConfigParser(allow_no_value=True)
config_file = os.path.join(os.path.dirname(__file__), 'NukiConfig.cfg')
config.read(config_file)

# IMPORTNAT: Authentication token needed for make api calls:
MASTER_AUTH_TOKEN = config['Bridge']['auth_token']  # MASTER_AUTH_TOKEN = "Vx6f37RwlGGJXXAk"

# (You can put this in the app, should be the same token that is in config file)


########################################################################################################################

# Nuki Brige Object
class NukiBridge:
    """ This class represents a Nuki Smart Bridge"""

    def __init__(self, bridge_id=None, ip=None, port=None, info_date=None, auth_token=None):
        self.bridge_id = bridge_id
        self.bridge_ip = ip
        self.bridge_port = port
        self.info_date = info_date
        self.auth_token = auth_token


########################################################################################################################

# Nuki Lock Objext
class NukiLock:
    """ This class represents a Nuki Smart Lock"""

    def __init__(self, lock_id=None, battery_critical=False, name=None, state_name=None, state_id=None, mode=None,
                 timestamp=None, device_type=None):
        self.lock_id = lock_id
        self.battery_critical = battery_critical
        self.name = name
        self.state_name = state_name
        self.state_id = state_id
        self.mode = mode
        self.timestamp = timestamp
        self.device_type = device_type


########################################################################################################################

# Nuki Api: Manage API calls and Bridge calls
class NukiApi:
    """ This class manage the calls to the Rest API of Nuki and to the Nuki Bridge wich ids set in the same network """

    @staticmethod
    def discover_brigdes():
        """ This method returns a JSON array with all bridges which have been connected to the Nuki Servers through the
        same IP address than the one calling the URL within the last 30 days. The array contains the local IP address,
        port, the ID of each bridge and the date of the last change of the entry in the JSON array."""

        url = EndpointsUrls.DISCOVER_BRIDGE.value
        # logger.info("Making Request to: " + url)

        # url = "https://webhook.site/524106ef-10a1-40a9-98fe-db60e0f79487"
        # Esta pagina permite devolver la respuesta que tu quieras (util)

        try:
            response = requests.get(url)
            str_data = response.content.decode("utf-8", "ignore")
            resp_dict = json.loads(str_data)

            # logger.info('Info: Code ' + str(response.status_code) + ' in request: \"' + url + '\" to Nuki Lock API')
            if resp_dict['errorCode'] == 0:

                if len(resp_dict['bridges']) == 0:
                    logger.error('There arent bridges in the actual network')
                    nuki_bridge_list = []
                    return nuki_bridge_list

                else:  # parse info
                    if len(resp_dict['bridges']) > 1:
                        logger.error('There are more than ONE Bridge in the actual network')

                    # return the bridge list:
                    nuki_bridge_list = []
                    for bridge_aux in resp_dict['bridges']:
                        aux = NukiBridge(bridge_aux['bridgeId'], bridge_aux['ip'],
                                         bridge_aux['port'], bridge_aux['dateUpdated'])
                        nuki_bridge_list.append(aux)
                    return nuki_bridge_list
            else:
                logger.error('Error Discovering Bridges in the actual network')
                return None

        except (HTTPError, ConnectionError, Timeout, RequestException) as e:
            logger.error("ERROR - Discover Bridges Error, Connection Error")
            logger.error('HTTP Error: ' + str(e.response) + ' in request: \"' + url + '\" to Nuki Lock API')
            return None

    @staticmethod
    def auth_bridge(bridge_ip, bridge_port):
        """ Enables the api (if not yet enabled) and returns the api token.
        If no api token has yet been set, a new (random) one is generated.
        When issuing this API-call the bridge turns on its LED for 30 seconds.
        The button of the bridge has to be pressed within this timeframe.
        Otherwise the bridge returns a negative success and no token."""

        url = EndpointsUrls.BRIDGE_AUTH.value.format(bridge_ip, bridge_port)
        # logger.info("Making Request to: " + url)

        try:
            response = requests.get(url)
            str_data = json.dumps(response.content.decode())
            res = json.loads(str_data)
            resp_dict = json.loads(res)

            # logger.info('Info: Code ' + str(response.status_code) + ' in request: \"' + url + '\" to Nuki Lock API')

            if resp_dict['success']:
                return resp_dict['token']
            else:
                logger.error('Error in bridge authentication, nobody pulse the button')
                return None

        except HTTPError as e:
            logger.error("ERROR - auth bridge error, Connection Error")
            logger.error('HTTP Error: ' + str(e.response) + ' in request: \"' + url + '\" to Nuki Lock API')

    @staticmethod
    def get_bridge_info(bridge_ip, bridge_port, auth_token, bridge_aux):
        """ Returns all Nuki devices in range and some device information of the bridge itself"""

        url = EndpointsUrls.BRIDGE_INFO.value.format(bridge_ip, bridge_port, auth_token)
        # logger.info("Making Request to: " + url)

        try:
            response = requests.get(url)
            if response.status_code != 401:
                str_data = json.dumps(response.content.decode())
                res = json.loads(str_data)
                resp_dict = json.loads(res)
                # logger.info('Info: Code ' + str(response.status_code) + ' in request: \"' + url + '\" to Nuki Lock API')

                if len(resp_dict) > 0:
                    if resp_dict['ids']['serverId'] is not None:
                        bridge_aux.bridge_id = resp_dict['ids']['serverId']
                    if len(resp_dict['scanResults']) > 0:
                        locker_list = []
                        for locker in resp_dict['scanResults']:
                            locker_list.append(
                                NukiLock(lock_id=locker['nukiId'], name=locker['name'],
                                         device_type=locker['deviceType']))
                        return locker_list
                    else:
                        logger.info("The target bridge dont have any conected locker")
                else:
                    logger.error("Error - response not contain bridge info")
            else:
                logger.info(
                    'Error: Code ' + str(response.status_code) + ' in request: \"' + url + '\" to Nuki Lock API')
                lock_list = []
                return lock_list

        except (HTTPError, ConnectionError, Timeout, RequestException) as e:
            logger.error("ERROR - Get Bridge Info Error, Connection Error")
            logger.error('HTTP Error: ' + str(e.response) + ' in request: \"' + url + '\" to Nuki Lock API')

    @staticmethod
    def get_lock_list(bridge_ip, bridge_port, auth_token):
        """ Returns a list of all paired Nuki devices to the bridge"""

        url = EndpointsUrls.LOCK_LIST.value.format(bridge_ip, bridge_port, auth_token)
        # logger.info("Making Request to: " + url)

        try:
            response = requests.get(url)

            if response.status_code != 401:
                str_data = response.content.decode("utf-8", "ignore")
                resp_dict = json.loads(str_data)
                # logger.info('Info: Code ' + str(response.status_code) + ' in request: \"' + url + '\" to Nuki Lock API')
                if len(resp_dict) == 0:
                    logger.error('There arent Lockers in the actual network')
                    return None

                else:  # parse info
                    if len(resp_dict) > 1:
                        logger.error('There are more than ONE Locker in the actual network')

                    # create the lock list
                    lock_list = []
                    for lock in resp_dict:
                        lock_aux = NukiLock(lock['nukiId'], lock['lastKnownState']['batteryCritical'],
                                            lock['name'], lock['lastKnownState']['stateName'],
                                            lock['lastKnownState']['state'], lock['lastKnownState']['mode'],
                                            lock['lastKnownState']['timestamp'], lock['deviceType'])
                        lock_list.append(lock_aux)
                    return lock_list
            else:
                logger.info(
                    'Error: Code ' + str(response.status_code) + ' in request: \"' + url + '\" to Nuki Lock API')
                lock_list = []
                return lock_list

        except (HTTPError, ConnectionError, Timeout, RequestException) as e:
            logger.error("ERROR - Cannot get lock list - Conexion error")
            logger.error('HTTP Error: ' + str(e.response) + ' in request: \"' + url + '\" to Nuki Lock API')

    @staticmethod
    def get_lock_state(bridge_ip, bridge_port, lock_id, auth_token, locker):
        """ Retrieves and returns the current lock state of a given Nuki device """

        url = EndpointsUrls.LOCK_STATE.value.format(bridge_ip, bridge_port, lock_id, auth_token)
        # logger.info("Making Request to: " + url)

        try:
            response = requests.get(url)

            if response.status_code == 401:
                logger.error('Error: Code ' + str(response.status_code) + '. The given token is invalid')
            elif response.status_code == 404:
                logger.error('Error: Code ' + str(response.status_code) + ' . The given Smart Lock is unknown')
            elif response.status_code == 503:
                logger.error('Error: Code ' + str(response.status_code) + '. The given Smart Lock is offline')
            else:
                str_data = response.content.decode("utf-8", "ignore")
                resp_dict = json.loads(str_data)
                # logger.info('Info: Code ' + str(response.status_code) + ' in request: \"' + url + '\" to Nuki Lock API')

                if resp_dict['success']:
                    if resp_dict['batteryCritical'] is not None:
                        locker.battery_critical = resp_dict['batteryCritical']
                    if resp_dict['stateName'] is not None:
                        locker.state_name = resp_dict['stateName']
                    if resp_dict['state'] is not None:
                        locker.state_id = resp_dict['state']
                    if resp_dict['mode'] is not None:
                        locker.mode = resp_dict['mode']
                else:
                    logger.error("ERROR - cannot get lock state Error, Connection Error")
                    logger.error('Error in get lock state "Success = False"')
                    return None

        except (HTTPError, ConnectionError, Timeout, RequestException) as e:
            logger.error('HTTP Error: ' + str(e.response) + ' in request: \"' + url + '\" to Nuki Lock API')

    @staticmethod
    def make_lock_action(bridge_ip, bridge_port, lock_id, auth_token, action):
        """ Performs a lock action on the given Nuki device """

        url = EndpointsUrls.LOCK_ACTION.value.format(bridge_ip, bridge_port, lock_id, auth_token, action)
        # logger.info("Making Request to: " + url)

        try:
            response = requests.get(url)
            if response.status_code == 400:
                logger.error('Error: Code ' + str(response.status_code) + '. The given action is invalid')
                return False
            elif response.status_code == 401:
                logger.error('Error: Code ' + str(response.status_code) + '. The given token is invalid')
                return False
            elif response.status_code == 404:
                logger.error('Error: Code ' + str(response.status_code) + ' . The given Smart Lock is unknown')
                return False
            elif response.status_code == 503:
                logger.error('Error: Code ' + str(response.status_code) + '. The given Smart Lock is offline')
                return False
            else:
                str_data = response.content.decode("utf-8", "ignore")
                resp_dict = json.loads(str_data)
                # logger.info('Info: Code ' + str(response.status_code) + ' in request: \"' + url + '\" to Nuki Lock API')

                if resp_dict['success']:
                    # logger.info("Success in locker action with code: " + str(action))
                    return True

                if not resp_dict['success']:
                    logger.error('Error in make lock action ( action code = ' + str(action) + ')')
                    return False

        except (HTTPError, ConnectionError, Timeout, RequestException) as e:
            logger.error("ERROR - cannot make lock action Error, Connection Error")
            logger.error('HTTP Error: ' + str(e.response) + ' in request: \"' + url + '\" to Nuki Lock API')


########################################################################################################################
# Methods for manage the config file

# Save config file
def save_config():
    with open('NukiConfig.cfg', 'w') as configfile:
        config.write(configfile)


# Read the config file and set the atributes of the target bridge object
def parse_config_bridge(bridge_aux):
    if config['Bridge']['bridge_id'] is not None:
        bridge_aux.bridge_id = config['Bridge']['bridge_id']
    if config['Bridge']['bridge_ip'] is not None:
        bridge_aux.bridge_ip = config['Bridge']['bridge_ip']
    if config['Bridge']['bridge_port'] is not None:
        bridge_aux.bridge_port = config['Bridge']['bridge_port']
    if config['Bridge']['info_date'] is not None:
        bridge_aux.info_date = config['Bridge']['info_date']
    if config['Bridge']['auth_token'] is not None:
        bridge_aux.auth_token = config['Bridge']['auth_token']


# Read the config file and set the atributes of the target locker object
def parse_config_locker(locker_aux):
    if config['Locker']['lock_id'] is not None:
        locker_aux.lock_id = config['Locker']['lock_id']
    if config['Locker']['battery_critical'] is not None:
        locker_aux.battery_critical = config['Locker']['battery_critical']
    if config['Locker']['name'] is not None:
        locker_aux.name = config['Locker']['name']
    if config['Locker']['state_name'] is not None:
        locker_aux.state_name = config['Locker']['state_name']
    if config['Locker']['state_id'] is not None:
        locker_aux.state_id = config['Locker']['state_id']
    if config['Locker']['mode'] is not None:
        locker_aux.mode = config['Locker']['mode']
    if config['Locker']['timestamp'] is not None:
        locker_aux.timestamp = config['Locker']['timestamp']
    if config['Locker']['device_type'] is not None:
        locker_aux.device_type = config['Locker']['device_type']


# Save the object atributes values into the config file
def save_config_bridge_to_file(bridge_aux):
    if bridge_aux.bridge_id is not None:
        config['Bridge']['bridge_id'] = str(bridge_aux.bridge_id)
    if bridge_aux.bridge_ip is not None:
        config['Bridge']['bridge_ip'] = str(bridge_aux.bridge_ip)
    if bridge_aux.bridge_port is not None:
        config['Bridge']['bridge_port'] = str(bridge_aux.bridge_port)
    if bridge_aux.info_date is not None:
        config['Bridge']['info_date'] = str(bridge_aux.info_date)
    if bridge_aux.auth_token is not None:
        config['Bridge']['auth_token'] = str(bridge_aux.auth_token)
    save_config()


# Save the object atributes values into the config file
def save_config_locker_to_file(locker_aux):
    if locker_aux.lock_id is not None:
        config['Locker']['lock_id'] = str(locker_aux.lock_id)
    if locker_aux.battery_critical is not None:
        config['Locker']['battery_critical'] = str(locker_aux.battery_critical)
    if locker_aux.name is not None:
        config['Locker']['name'] = str(locker_aux.name)
    if locker_aux.state_name is not None:
        config['Locker']['state_name'] = str(locker_aux.state_name)
    if locker_aux.state_id is not None:
        config['Locker']['state_id'] = str(locker_aux.state_id)
    if locker_aux.mode is not None:
        config['Locker']['mode'] = str(locker_aux.mode)
    if locker_aux.timestamp is not None:
        config['Locker']['timestamp'] = str(locker_aux.timestamp)
    if locker_aux.device_type is not None:
        config['Locker']['device_type'] = str(locker_aux.device_type)
    save_config()


# Rewrites the config file to Null values except token
def clear_config_file():
    config['Bridge']['bridge_id'] = None
    config['Bridge']['bridge_ip'] = None
    config['Bridge']['bridge_port'] = None
    config['Bridge']['info_date'] = None
    config['Bridge']['auth_token'] = MASTER_AUTH_TOKEN
    config['Locker']['lock_id'] = None
    config['Locker']['battery_critical'] = None
    config['Locker']['name'] = None
    config['Locker']['state_name'] = None
    config['Locker']['state_id'] = None
    config['Locker']['mode'] = None
    config['Locker']['timestamp'] = None
    config['Locker']['device_type'] = None
    save_config()


########################################################################################################################

class DoorActions:
    """ This class is for make operations in the target door. This class manipulates NukiLock, NukiBridge and NukiApi
    classes, all the methos of this class read or write into the config file """

    @staticmethod
    def open_door():
        """ This method makes the necessary calls to the NukiApi class for open the door lock"""

        # First read the config file for check if there are saved Bridge and Locker parameters
        bridge = NukiBridge()
        locker = NukiLock()
        parse_config_bridge(bridge)
        parse_config_locker(locker)

        # if esentials values are missing we make the correct api call for get them
        if bridge.auth_token is None:
            logger.error("ERROR - AUTHENTICATION TOKEN NOT FOUND")
            logger.error(
                "ERROR - Please make get_auth_token call and pulse the button in less than 30 seconds for continue, or write the token that its in the app into the config file")
            bridge.auth_token = MASTER_AUTH_TOKEN
            # logger.error("INFO - please retry the operation")
        else:
            if bridge.bridge_id is None or bridge.bridge_ip is None or bridge.bridge_port is None:
                token = bridge.auth_token  # For not lose the value updating the bridge info
                bridge_list = NukiApi.discover_brigdes()
                if len(bridge_list) > 0:
                    bridge = bridge_list[0]
                    bridge.auth_token = token

            if locker.lock_id is None or locker.state_name is None or locker.state_id is None:
                locker_list = NukiApi.get_lock_list(bridge.bridge_ip, bridge.bridge_port, bridge.auth_token)
                if len(locker_list) > 0:
                    locker = locker_list[0]

            # make the call to open the door
            success = NukiApi.make_lock_action(bridge.bridge_ip, bridge.bridge_port, locker.lock_id, bridge.auth_token,
                                               LockActions.UNLOCK.value)
            if success:
                # logger.info("INFO - The door operation has been done sucesfully")
                save_config_bridge_to_file(bridge)
                save_config_locker_to_file(locker)
            if not success:
                logger.error("ERROR - he door operation has not been done sucesfully or the method return false")
                clear_config_file()

    @staticmethod
    def close_door():
        """ This method makes the necessary calls to the NukiApi class for close the door lock."""

        # First read the config file for check if there are saved Bridge and Locker parameters
        bridge = NukiBridge()
        locker = NukiLock()
        parse_config_bridge(bridge)
        parse_config_locker(locker)

        # if esentials values are missing we make the correct api call for get them
        if bridge.auth_token is None:
            logger.error("ERROR - AUTHENTICATION TOKEN NOT FOUND")
            logger.error(
                "ERROR - Please make get_auth_token call and pulse the button in less than 30 seconds for continue, or write the token that its in the app into the config file")
            bridge.auth_token = MASTER_AUTH_TOKEN
            # logger.error("INFO - please retry the operation")
        else:
            if bridge.bridge_id is None or bridge.bridge_ip is None or bridge.bridge_port is None:
                token = bridge.auth_token
                bridge_list = NukiApi.discover_brigdes()
                if len(bridge_list) > 0:
                    bridge = bridge_list[0]
                    bridge.auth_token = token

            if locker.lock_id is None or locker.state_name is None or locker.state_id is None:
                locker_list = NukiApi.get_lock_list(bridge.bridge_ip, bridge.bridge_port, bridge.auth_token)
                if len(locker_list) > 0:
                    locker = locker_list[0]

            # make the call to open the door
            success = NukiApi.make_lock_action(bridge.bridge_ip, bridge.bridge_port, locker.lock_id, bridge.auth_token,
                                               LockActions.LOCK.value)
            if success:
                # logger.info("INFO - The door operation has been done sucesfully")
                save_config_bridge_to_file(bridge)
                save_config_locker_to_file(locker)
            if not success:
                logger.error("ERROR - he door operation has not been done sucesfully or the method return false")
                clear_config_file()

    @staticmethod
    def open_unlatch_door():
        """ This method makes the necessary calls to the NukiApi class for open/unlatch the door lock"""

        # First read the config file for check if there are saved Bridge and Locker parameters
        bridge = NukiBridge()
        locker = NukiLock()
        parse_config_bridge(bridge)
        parse_config_locker(locker)

        # if esentials values are missing we make the correct api call for get them
        if bridge.auth_token is None:
            logger.error("ERROR - AUTHENTICATION TOKEN NOT FOUND")
            logger.error(
                "ERROR - Please make get_auth_token call and pulse the button in less than 30 seconds for continue, or write the token that its in the app into the config file")
            bridge.auth_token = MASTER_AUTH_TOKEN
            # logger.error("INFO - please retry the operation")
        else:
            if bridge.bridge_id is None or bridge.bridge_ip is None or bridge.bridge_port is None:
                token = bridge.auth_token  # For not lose the value updating the bridge info
                bridge_list = NukiApi.discover_brigdes()
                if len(bridge_list) > 0:
                    bridge = bridge_list[0]
                    bridge.auth_token = token

            if locker.lock_id is None or locker.state_name is None or locker.state_id is None:
                locker_list = NukiApi.get_lock_list(bridge.bridge_ip, bridge.bridge_port, bridge.auth_token)
                if len(locker_list) > 0:
                    locker = locker_list[0]

            # Checks if the door is unlocked or unlatched
            success = False
            locker_list = NukiApi.get_lock_list(bridge.bridge_ip, bridge.bridge_port, bridge.auth_token)
            if locker_list is not None:
                if len(locker_list) > 0:
                    locker = locker_list[0]

                if locker.state_id == 1:  # (1 = locked)
                    # make the call to open the door
                    success = NukiApi.make_lock_action(bridge.bridge_ip, bridge.bridge_port, locker.lock_id,
                                                       bridge.auth_token,
                                                       LockActions.UNLOCK.value)
                    # The door is unlocked, now unlatch
                    success = NukiApi.make_lock_action(bridge.bridge_ip, bridge.bridge_port, locker.lock_id,
                                                       bridge.auth_token,
                                                       LockActions.UNLATCH.value)

                if locker.state_id == 3:  # (3 = unlocked)
                    # make the call to unlatch the door
                    success = NukiApi.make_lock_action(bridge.bridge_ip, bridge.bridge_port, locker.lock_id,
                                                       bridge.auth_token,
                                                       LockActions.UNLATCH.value)

                if success:
                    # logger.info("INFO - The door operation has been done sucesfully")
                    save_config_bridge_to_file(bridge)
                    save_config_locker_to_file(locker)
                if not success:
                    logger.error("ERROR - he door operation has not been done sucesfully or the method return false")
                    clear_config_file()


def get_authentication_token(bridge_aux):
    """ This method makes the calls to get the Authentication Token and save the token to the config file.
    Its needed to press the Bridge button in less than 30 seconds for get the server response """

    token = NukiApi.auth_bridge(bridge_aux.bridge_ip, bridge_aux.bridge_port)
    if token is not None:
        bridge_aux.auth_token = token
        if config['Bridge']['auth_token'] is not None:
            if config['Bridge']['auth_token'] != token:
                config['Bridge']['auth_token'] = token
                save_config()
        else:
            config['Bridge']['auth_token'] = token
            save_config()


def update_locker_info(bridge_aux, locker_aux, auth_token):
    """ This method update the locker info and status, also update de config file"""
    locker_list = NukiApi.get_lock_list(bridge_aux.bridge_ip, bridge_aux.bridge_port, auth_token)
    if len(locker_list) > 0:
        locker_aux = locker_list[0]
        save_config_locker_to_file(locker_aux)
        save_config()


def update_bridge_info(bridge_aux):
    """ This method update the bridge info and status, also update de config file"""
    token = MASTER_AUTH_TOKEN
    bridge_list = NukiApi.discover_brigdes()
    if len(bridge_list) > 0:
        bridge_aux = bridge_list[0]
        bridge_aux.auth_token = token
        save_config_bridge_to_file(bridge_aux)
        save_config()


########################################################################################################################

# Enum class for API urls
class EndpointsUrls(Enum):
    DISCOVER_BRIDGE = "https://api.nuki.io/discover/bridges"
    BRIDGE_AUTH = "http://{}:{}/auth"
    BRIDGE_INFO = "http://{}:{}/info?token={}"
    LOCK_LIST = "http://{}:{}/list?token={}"
    LOCK_STATE = "http://{}:{}/lockState?nukiId={}&token={}"
    LOCK_ACTION = "http://{}:{}/lockAction?nukiId={}&token={}&action={}"


# Enum class for Nuki Lock Actions
class LockActions(Enum):
    UNLOCK = 1
    LOCK = 2
    UNLATCH = 3
    LOCK_AND_GO = 4
    LOCK_AND_GO_WITH_UNLATCH = 5


# Enum class for Nuki Lock States
class LockStates(Enum):
    UNCALIBRATED = 0
    LOCKED = 1
    UNLOCKING = 2
    UNLOCKED = 3
    LOCKING = 4
    UNLOCKED_AND_GO = 6
    UNLATCHING = 7
    BOOT_RUN = 253
    MOTOR_BLOCKED = 254
    UNDEFINED = 255


# Enum class for Nuki Device Types
class NukiDeviceTypes(Enum):
    SMARTLOCK = 0
    OPENER = 2



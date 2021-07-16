#!/usr/bin/env python
# -*- coding: utf-8 -*-
# from LCDManager import LCDManager
import os
import subprocess

from serial import SerialException

from SQLiteManager import SQLiteManager

# import I2C_LCD_driver
from time import *
import time
import datetime
# import SDL_DS1307
import serial
# import thread
import threading

import sqlite3
# from flask import Flask, request
# from thread import start_new_thread
import RPi.GPIO as GPIO  # import the GPIO library, that only exist in the raspberryPi

import string
from threading import Timer

import logging

# imports NukiLocker Module (Smart Lock From used in Cuenca)
# La siguiente linea debe estar comentada si es la oficina de Madrid:
# import NukiLock

# Define BBDD Manager
sqliteM = SQLiteManager()

# Set Up pins in RaspberryPi
buzzer_pin = 26
glassGate = 22
greenGate = 27
buzzer2_pin = 17
GPIO.setmode(GPIO.BCM)  # Rasp Pin Reference Mode ("BCM" = by his number, "Board" by his name (GPIO2))
GPIO.setwarnings(False) # Desactivate the warning of the rasp pins
GPIO.setup(buzzer_pin, GPIO.OUT)  # Setting the pins mode, in this case is an output pin
GPIO.setup(glassGate, GPIO.OUT)
GPIO.setup(greenGate, GPIO.OUT)
GPIO.setup(buzzer2_pin, GPIO.OUT)

GPIO.setwarnings(False)  # Desactivate the warning of the rasp pins
# (Sometimes there are warnings about the pins in use that annoy a lot)

# Message ID Codes:
DEFAULT_ACCESS_MESSAGE_ID = 2
DEFAULT_EXIT_MESSAGE_ID = 3
DEFAULT_STAND_BY_MESSAGE_ID = 1

conn = sqlite3.connect('/home/pi/AccesControl/access2.db', check_same_thread=False)  # Create a BBDD named access2.db

# The next variables are not used, but was used for set the the text to show on a LCD screen
noAccesText = "Acceso denegado"
accessText = "Acceso concedido"


##lcd = LCDManager(sqliteM.standByMessagePattern())

# LOGGER
if not os.path.exists("/home/pi/AccesControl/logs"):
    os.makedirs("/home/pi/AccesControl/logs")
    log_filename='/home/pi/AccesControl/logs/AccessControlInternalLog.log'
else:
    log_filename = '/home/pi/AccesControl/logs/AccessControlInternalLog.log'

logger = logging.getLogger('log_AccessControl')
logger.setLevel(logging.DEBUG)
fh = logging.FileHandler(log_filename)
fh.setLevel(logging.DEBUG)
logger.addHandler(fh)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
fh.setFormatter(formatter)
logger.addHandler(fh)



def buzz(access):
    """ This method is used for point out that the door is opening playing sounds
        @:param access - boolean tha indicate if the access is true or not"""

    if access:
        GPIO.output(buzzer_pin, GPIO.HIGH)  # set buzzer_pin to 1/GPIO.HIGH/True
        time.sleep(0.05)  # wait 5ms
        GPIO.output(buzzer_pin, GPIO.LOW)  # set buzzer_pin to 0/GPIO.LOW/False
        time.sleep(0.05)
        GPIO.output(buzzer_pin, GPIO.HIGH)
        time.sleep(0.05)
        GPIO.output(buzzer_pin, GPIO.LOW)
        time.sleep(0.05)
    else:
        GPIO.output(buzzer_pin, GPIO.HIGH)
        time.sleep(1)
        GPIO.output(buzzer_pin, GPIO.LOW)


def buzzOutter(access):
    """ This method is used for point out that the door is Clossing playing sounds
        @:param access - boolean tha indicate if the access is true or not"""

    if access:
        GPIO.output(buzzer2_pin, GPIO.HIGH)  # set buzzer2_pin to 1/GPIO.HIGH/True
        time.sleep(0.05)  # wait 5ms
        GPIO.output(buzzer2_pin, GPIO.LOW)  # set buzzer2_pin to 0/GPIO.LOW/False
        time.sleep(0.05)
        GPIO.output(buzzer2_pin, GPIO.HIGH)
        time.sleep(0.05)
        GPIO.output(buzzer2_pin, GPIO.LOW)
        time.sleep(0.05)
    else:
        GPIO.output(buzzer2_pin, GPIO.HIGH)
        time.sleep(1)
        GPIO.output(buzzer2_pin, GPIO.LOW)


def openGates():
    """ This method is used for activate the pins that use the door´s rele, and open the door """

    duration = 5  # Duration of the time that the door will be open (in seconds)
    GPIO.output(glassGate, True)  # set glassGate pin to 1/GPIO.HIGH/True
    GPIO.output(greenGate, True)

    # open NukiLocker (NukiLock module )
    # La siguiente linea debe estar comentada si es la oficina de Madrid:

    # NukiLock.DoorActions.open_unlatch_door()

    time.sleep(duration)  # wait with pin 18 high

    GPIO.output(glassGate, False)  # set glassGate pin to 1/GPIO.HIGH/True
    GPIO.output(greenGate, False)  # set greenGate pin to 1/GPIO.HIGH/True
######################################################################################################

# Config of the serial ports of the rasp used in the two RFID card readers
command = '''dmesg | awk '/tty/ && /USB/ {print "\/dev/"$10}'|tail -1'''

# Inicialitacion (The process restart each 5 minutes, this close the door if is open)
GPIO.output(glassGate, False)  # set glassGate pin to 1/GPIO.HIGH/True
time.sleep(0.05)
GPIO.output(greenGate, False)  # set greenGate pin to 1/GPIO.HIGH/True
time.sleep(0.05)
GPIO.output(buzzer_pin, False)
time.sleep(0.05)
GPIO.output(buzzer2_pin , False)


try:
    portVal=subprocess.check_output(command, shell = True)
    port = portVal.replace("\n","").replace("\\","")
    # logger.info("initial asigned port of usb - serial adapter:" + port)

    # innerSerial = serial.Serial(port='/dev/ttyUSB0', baudrate=9600, parity=serial.PARITY_NONE, stopbits=serial.STOPBITS_ONE,
    #                             bytesize=serial.EIGHTBITS, timeout=0.01)

    innerSerial = serial.Serial(port=port, baudrate=9600, parity=serial.PARITY_NONE, stopbits=serial.STOPBITS_ONE,
                                 bytesize=serial.EIGHTBITS, timeout=0.01) # Interior RFID Card Reader
    outterSerial = serial.Serial(port='/dev/ttyAMA0', baudrate=9600, parity=serial.PARITY_NONE,
                                 stopbits=serial.STOPBITS_ONE, bytesize=serial.EIGHTBITS, timeout=0.008) # Exterior RFID Reader
except SerialException  as ei:
    logger.error("EXCEPTION in initial usb ports assignation")
    logger.error(ei)
    os.system("sudo reboot")


def readInnerSensor():
    """ This method is used for read the Acess Card in the Card reader in the entrance door"""

    global innerCount  # Activate the global variable
    global readingInnerCard
    global innerPreviousCard
    global innerSerial
    innerCount = innerCount + 1

    global command
    global port
    global portVal

    try:
        x = innerSerial.readline()  # Read bytes from the serial port of the entrance door (entrance Card Reader)
        if len(x) > 0:
            x = x[:14]
            player = ''.join(filter(lambda c: c in string.printable, x))
            if player == "000000000000":
                return
            print(x)
            readingInnerCard = True
            innerCount = 0

            if x != innerPreviousCard:  # if the Card is not the previous Card, get the user id and save it into the DB
                innerPreviousCard = x
                userId = checkCard(innerPreviousCard, 1)
                saveAccess(userId, 1,innerPreviousCard)

        if innerCount > 40 and readingInnerCard == True:  # if the card was already read, we release and initialize the varibales for read the next card
            readingInnerCard = False
            innerPreviousCard = ""
            print("Released inner")

    except SerialException  as e:
        print("The usb adapter to serial port failed again, launching bashSerialAdapterScript")
        os.system("sudo bash bashSerialAdapterReset")
        print("Script bashSerialAdapterReset done")

        logger.error("EXCEPTION in readInnerSensor:")
        logger.error(e)

        # Reasign the port of usb-serial adapter (Last conected USB)
        portVal = subprocess.check_output(command, shell=True)
        port = portVal.replace("\n", "").replace("\\", "")
        logger.info("readInnerSensor method: usb - serial adapter port asigned: " + port)
        try:
            innerSerial = serial.Serial(port=port, baudrate=9600, parity=serial.PARITY_NONE,
                                        stopbits=serial.STOPBITS_ONE,
                                        bytesize=serial.EIGHTBITS, timeout=0.01)
        except serial.serialutil.SerialException as e2:
            logger.error("readInnerSensor method: usb - failed handling the exception, port: " + port)
            logger.error(e2)
            os.system("sudo reboot")

        # When the error happen we have to close the door because  employe access is not save
        time.sleep(1)  # wait with pin 18 high
        GPIO.output(glassGate, False)  # set glassGate pin to 1/GPIO.HIGH/True
        time.sleep(0.05)
        GPIO.output(greenGate, False)  # set greenGate pin to 1/GPIO.HIGH/True

def readOutterSensor():
    """ This method is used for read the Acess Card in the Card reader in the exit door"""

    global outterCount
    global readingOutterCard
    global outterPreviousCard
    outterCount = outterCount + 1

    try:
        x = outterSerial.readline()  # Read bytes from the serial port of the exit door (exit Card Reader)
        if len(x) > 0:
            x = x[:14]
            player = ''.join(filter(lambda c: c in string.printable, x))
            if player == "000000000000":
                return
            readingOutterCard = True
            outterCount = 0
            if x != outterPreviousCard:  # if the Card is not the previous Card, get the user id and save it into the DB
                outterPreviousCard = x
                userId = checkCard(outterPreviousCard, 0)
                saveAccess(userId, 0,outterPreviousCard)

        if outterCount > 40 and readingOutterCard == True:  # if the card was already read, we release and initialize the varibales for read the next card
            readingOutterCard = False
            outterPreviousCard = ""
            print("Released outter")

    except SerialException  as e:
        global innerSerial
        global port
        global portVal

        print("The usb adapter to serial port failed again, launching bashSerialAdapterScript")
        os.system("sudo bash bashSerialAdapterReset")
        print("Script bashSerialAdapterReset done")

        logger.error("EXCEPTION in readOutterSensor:")
        logger.error(e)

        # Reasign the port of usb-serial adapter (Last conected USB)
        portVal = subprocess.check_output(command, shell=True)
        port = portVal.replace("\n", "").replace("\\", "")
        logger.info("readOutterSensor method: usb - serial adapter port asigned: " + port)
        try:
            innerSerial = serial.Serial(port=port, baudrate=9600, parity=serial.PARITY_NONE,
                                        stopbits=serial.STOPBITS_ONE,
                                        bytesize=serial.EIGHTBITS, timeout=0.01)
        except serial.serialutil.SerialException as e2:
            logger.error("readOutterSensor method: usb - failed handling the exception, port: " + port)
            logger.error(e2)
            os.system("sudo reboot")


def saveAccess(userId, gate, card):
    """ This method is used for save into the SQLite database the access of a user (Saves the card id of the user, the gate, and the time of operation)
    @:param userdID - the user id
    @:param gate - if the user exits or enter (0/1)"""
    print("Saving card")
    c = conn.cursor()  # Creates a object Cursor, that is used for execute SQLite querys
    success = 0
    if userId > 0:
        success = 1
    card = card.decode('ascii', 'ignore')
    c.execute("INSERT INTO access_log (user_id, gate, success, timestamp, card) VALUES ('" + str(userId) + "', " + str(
        gate) + ", " + str(success) + ", " + str(int(time.time())) + ", \'" + str(card) +"\');")  # Query
    conn.commit()  # Saves the changes that we made to the db


def saveCard(card):
    """ This method is used for save into the SQLite database the card of a user
     @:param card - the card code"""
    print("Saving card")
    c = conn.cursor()  # Creates a object Cursor, that is used for execute SQLite querys
    c.execute("INSERT OR REPLACE INTO cards VALUES ('" + card + "');")  # Query
    conn.commit()  # Saves the changes that we made to the db


def saveCards(cards):
    """ This method is used for save into the SQLite database a card List (Saves the cards of some users)
      @:param cards - a array with cards codes"""

    print("Saving cards")
    c = conn.cursor()  # Creates a object Cursor, that is used for execute SQLite querys
    cardsList = "'),('".join(cards)
    query = "INSERT INTO cards VALUES ('" + cardsList + "');"  # Query
    c.execute(query)
    conn.commit()  # Saves the changes that we made to the db


def deleteCards():
    """ This method is used for delete from the SQLite database the card  of a user"""

    print("Deleting Cards")
    c = conn.cursor()  # Creates a object Cursor, that is used for execute SQLite querys
    query = "DELETE FROM cards"  # Query
    print(query)
    c.execute(query)
    conn.commit()  # Saves the changes that we made to the db


def checkCard(card, gate):
    """ This method is used for check from the SQLite database if the card of a user exists already
    @:param card - the card code
    @:param gate - if the user exits or enter (0/1)d """

    print("Checking card: " + card)
    c = conn.cursor()  # Creates a object Cursor, that is used for execute SQLite querys
    card = card[:-1]
    card = card[1:]
    query = str("SELECT * FROM users WHERE card = '" + card + "';")  # Query
    print(query)
    c.execute(query)
    result = c.fetchone()  # Retrieves the next row of the query result set and returns a single sequence, or None
    print(result)
    exists = result > 0
    if exists:
        print("Esta bien")
        # buzz(600, 0.08)
        threading.Thread(target=buzz, args=(True,)).start()  # Create a paralel thread for the buzzer in method

        # buzzOutter(True)
        threading.Thread(target=buzzOutter, args=(True,)).start()  # Create a paralel thread for the buzzer out method
        # openGates(3)
        threading.Thread(target=openGates).start()  # Create a paralel thread for openGates method

        # # Used for the LCD Display:

        # # writeTextToLcd(accessText)
        #
        message_id = DEFAULT_ACCESS_MESSAGE_ID
        if gate == 1:
            message_id = DEFAULT_EXIT_MESSAGE_ID
        #
        # # print sqliteM.getMessageForUser(result[0], message_id)
        # # try:
        # # 	lcd.write(sqliteM.getMessageForUser(result[0], message_id), 3)
        # # except:
        # #		pass

        return result[0]
    else:
        print("esta mal")
        threading.Thread(target=buzzOutter,
                         args=(False,)).start()  # Create a paralel thread for the buzzer method (exit)

        threading.Thread(target=buzz, args=(False,)).start()  # Create a paralel thread for the buzzer method (entrance)

        # buzzOutter(False)
        ##try:
        ##	lcd.write("Tarjeta incorrecta", 3)
        ##except:
        ##	pass
        # writeTextToLcd(noAccesText)
        return -1


def openRelay():  # DO NOTHING
    print("Opening relay")


def getHour():
    """ This method returns the actual time in the specificate format"""

    return time.strftime("%H:%M")


# thread.start_new_thread(readCard,())
# start_new_thread(readCard,(1,))


# print ds1307.read_datetime().strftime("%Y-%m-%d %H:%M:%S")

# print getHour()
# readCard()

# Global Variables that are used in the module:
innerCount = 0
outterCount = 0
readingOutterCard = False
outterPreviousCard = ""
readingInnerCard = False
innerPreviousCard = ""

# The two functions that manage the Card Readers are always running
while 1:
    readOutterSensor()
    readInnerSensor()

# app = Flask(__name__)
#
# @app.route('/synchronize', methods=['POST'])
# def hello_world():
# 	json = request.get_json(silent=True)
#
# 	if json and len(json) > 0:
# 		if len(json) == 1:
# 			saveCard(json[0])
# 		else:
# 			json = list(set(json))
# 			deleteCards()
# 			saveCards(json)
# 	return 'OK'
#
#
#
# if __name__ == '__main__':
#     app.run(host="192.168.10.97", port="3000")
# while 1:
#    pass

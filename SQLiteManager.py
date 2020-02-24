import sqlite3
import random


class SQLiteManager:
    """ This class Manage the SQLite DB """

    def __init__(self):
        self.conn = sqlite3.connect('/home/pi/AccesControl/access2.db', check_same_thread=False)

    # self.conn = sqlite3.connect('/Users/javierbalboa/Documents/Proyectos/Control de Acceso/pi/access2.db', check_same_thread=False)

    def check(self):
        """ This method check if the connection with the db is alive and all is ok"""

        c = self.conn.cursor()

        query = str("SELECT * FROM users LIMIT 1")
        c.execute(query)
        result = c.fetchone()
        print(result)

    def standByMessagePattern(self):
        """ Get the message from messages table"""

        c = self.conn.cursor()
        query = str("SELECT message FROM messages WHERE id = 1")
        c.execute(query)
        message = c.fetchone()[0]
        return message

    def getMessageForUser(self, user, messageId):
        """ Get the messages from messages relations table  by user id
        @:param user - user
        @:param messageId - the message id"""

        c = self.conn.cursor()

        query = str("SELECT message_id FROM messages_relations WHERE user_id = " + str(user) + ";")
        c.execute(query)
        messages = c.fetchall()

        # messageId = 2
        if (len(messages)) > 0:
            messageId = messages[random.randint(0, len(messages) - 1)][0]

        query = str("SELECT message FROM messages WHERE id = " + str(messageId) + ";")
        c.execute(query)
        message = c.fetchone()[0]
        return message

    def getUsers(self):
        """ Get al the users of the db """

        c = self.conn.cursor()
        query = str(
            "SELECT users.id, names.name, names.surname FROM users LEFT JOIN names ON users.id = names.user_id WHERE names.name != '';")
        c.execute(query)
        users = c.fetchall()
        return users

    def getMessagesForUser(self, user):
        """ get messages and messaages relations from db by user id
        @:param user - user"""

        c = self.conn.cursor()
        if user == "0":
            query = str("SELECT id, message FROM messages")
        else:
            query = str(
                "SELECT messages.id, messages.message FROM messages LEFT JOIN messages_relations ON messages.id = messages_relations.message_id WHERE messages_relations.user_id = " + str(
                    user) + ";")
        c.execute(query)
        messages = c.fetchall()
        return messages

    def setMessageForUser(self, message, user):
        """ Insert a message for a user into db
        @:param message - message for set
        @:param user """

        c = self.conn.cursor()
        query = str("INSERT INTO messages (message) VALUES ('" + message + "');")
        c.execute(query)
        self.conn.commit()
        query = str("SELECT seq FROM sqlite_sequence WHERE name='messages';")
        c.execute(query)
        messages = c.fetchall()
        lastId = messages[0][0]
        query = str(
            "INSERT INTO messages_relations (user_id, message_id) VALUES (" + str(user) + ", " + str(lastId) + ")")
        c.execute(query)
        self.conn.commit()

    def setExistingMessageForUser(self, messageId, user):
        """" create the relation between a message and a user
        @:param user - user
        @:param messageId - the message id """

        c = self.conn.cursor()
        query = str(
            "INSERT INTO messages_relations (user_id, message_id) VALUES (" + str(user) + ", " + str(messageId) + ")")
        c.execute(query)
        self.conn.commit()

    def deleteMessageForUser(self, messageId, user):
        """ delete the relations of a user and his message
        @:param user - user
        @:param messageId - the message id"""

        c = self.conn.cursor()
        query = str(
            "DELETE FROM messages_relations WHERE message_id = " + str(messageId) + " AND user_id = " + str(user))
        c.execute(query)
        self.conn.commit()

    def deleteMessage(self, messageId):
        """ Delete a message by his id
        @:param messageId - the message id"""

        c = self.conn.cursor()
        query = str("DELETE FROM messages_relations WHERE message_id = " + str(messageId))
        c.execute(query)
        query = str("DELETE FROM messages WHERE id = " + str(messageId))
        c.execute(query)
        self.conn.commit()

    def modifyMessage(self, messageId):
        """ modify a message by his id
        @:param messageId - the message id"""

        c = self.conn.cursor()
        query = str("DELETE FROM messages_relations WHERE message_id = " + str(messageId))
        c.execute(query)
        query = str("DELETE FROM messages WHERE id = " + str(messageId))
        c.execute(query)
        self.conn.commit()

import sqlite3

def connect ():
    connection = sqlite3.connect("buddingkisan.db")
    return connection

def createtable():
    connection = connect()
    cursor =  connection.cursor

    cursor.execute("""CREATE TABLE IF NOT EXIST farmers(
    id INTEGER PRIMARYKEY AUTOINCREMENT,
    name TEXT NOTNULL,
    phone TEXT NOTNULL,
    location TEXT NOTNULL
    )""")

    connection.commit()
    connection.close()

    createtable()

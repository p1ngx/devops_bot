import logging
import os
import re

from dotenv import load_dotenv
from telegram.ext import *
import paramiko
import psycopg2


logging.basicConfig(
    filename='bot.log',
    level=logging.INFO,
    format='%(asctime)s %(message)s'
)


load_dotenv()

TOKEN = os.getenv('TOKEN')

RM_HOST = os.getenv('RM_HOST')
RM_PORT = int(os.getenv('RM_PORT'))
RM_USER = os.getenv('RM_USER')
RM_PASSWORD = os.getenv('RM_PASSWORD')

DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')
DB_HOST = os.getenv('DB_HOST')
DB_PORT = os.getenv('DB_PORT')
DB_DATABASE = os.getenv('DB_DATABASE')

user_state = {}
pending_data = {}

def ssh_command(command):

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    try:
        client.connect(
            hostname=RM_HOST,
            port=RM_PORT,
            username=RM_USER,
            password=RM_PASSWORD
        )

        stdin, stdout, stderr = client.exec_command(command)

        result = stdout.read().decode('utf-8', errors='replace')
        error = stderr.read().decode('utf-8', errors='replace')

        exit_code = stdout.channel.recv_exit_status()

        return result, error, exit_code

    finally:
        client.close()

def db_query(query):

    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_DATABASE
    )

    cursor = conn.cursor()

    cursor.execute(query)

    result = cursor.fetchall()

    cursor.close()
    conn.close()

    return result


def db_execute(query, values):

    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_DATABASE
    )

    cursor = conn.cursor()

    cursor.execute(query, values)

    conn.commit()

    cursor.close()
    conn.close()


async def start(update, context):

    text = """
Доступные команды:

/find_email
/find_phone_number
/verify_password

/get_release
/get_uname
/get_uptime
/get_df
/get_free
/get_mpstat
/get_w
/get_auths
/get_critical
/get_ps
/get_ss
/get_apt_list
/get_services
/get_repl_logs
/get_emails
/get_phone_numbers
"""

    await update.message.reply_text(text)

async def find_email(update, context):

    user_state[update.message.chat_id] = 'email'

    await update.message.reply_text(
        'Отправьте текст'
    )


async def find_phone(update, context):

    user_state[update.message.chat_id] = 'phone'

    await update.message.reply_text(
        'Отправьте текст'
    )


async def verify_password(update, context):

    user_state[update.message.chat_id] = 'password'

    await update.message.reply_text(
        'Введите пароль'
    )


async def message(update, context):

    text = update.message.text

    chat_id = update.message.chat_id

    state = user_state.get(chat_id)

    if state == 'email':

        pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'

        emails = re.findall(pattern, text)

        if emails:
            result = '\n'.join(emails)

            pending_data[chat_id] = emails

            user_state[chat_id] = 'save_email'

            await update.message.reply_text(
                f'Найдены email:\n\n{result}\n\nСохранить в БД? (Да/Нет)'
            )

            return

    elif state == 'phone':

        pattern = r'(\+7|8)[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}'

        phones = re.finditer(pattern, text)

        result = []

        for phone in phones:

            result.append(phone.group())

        if result:

            phones_text = '\n'.join(result)

            pending_data[chat_id] = result

            user_state[chat_id] = 'save_phone'

            await update.message.reply_text(
                f'Найдены номера:\n\n{phones_text}\n\nСохранить в БД? (Да/Нет)'
            )

        else:

            await update.message.reply_text(
                'Номера не найдены'
            )

        return

    elif state == 'save_email':

        if text.lower() in ['да', 'yes', 'y']:

            try:

                for email in pending_data[chat_id]:
                    db_execute(
                        "INSERT INTO emails(email) VALUES (%s)",
                        (email,)
                    )

                await update.message.reply_text(
                    'Email успешно сохранены'
                )

            except Exception as e:

                await update.message.reply_text(
                    f'Ошибка: {e}'
                )

        else:

            await update.message.reply_text(
                'Сохранение отменено'
            )

        pending_data.pop(chat_id, None)
        user_state[chat_id] = None

    elif state == 'save_phone':

        if text.lower() in ['да', 'yes', 'y']:

            try:

                for phone in pending_data[chat_id]:
                    db_execute(
                        "INSERT INTO phones(phone) VALUES (%s)",
                        (phone,)
                    )

                await update.message.reply_text(
                    'Номера успешно сохранены'
                )

            except Exception as e:

                await update.message.reply_text(
                    f'Ошибка: {e}'
                )

        else:

            await update.message.reply_text(
                'Сохранение отменено'
            )

        pending_data.pop(chat_id, None)
        user_state[chat_id] = None

    elif state == 'password':

        pattern = r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[!@#$%^&*()]).{8,}$'

        if re.match(pattern, text):

            await update.message.reply_text(
                'Пароль сложный'
            )

        else:

            await update.message.reply_text(
                'Пароль простой'
            )
    elif state == 'apt':

        if text == 'ALL':

            command = 'apt list --installed'

        else:

            command = f'apt list --installed | grep {text}'

        result = ssh_command(command)

        if result:

            await send_large_message(update, result)

        else:

            await update.message.reply_text(
                'Пакет не найден'
            )

    user_state[chat_id] = None

async def send_large_message(update, text):

    for i in range(0, len(text), 4000):

        await update.message.reply_text(
            text[i:i + 4000]
        )

async def get_release(update, context):

    result = ssh_command('lsb_release -a')

    await update.message.reply_text(result)


async def get_uname(update, context):

    result = ssh_command('uname -a')

    await update.message.reply_text(result)


async def get_uptime(update, context):

    result = ssh_command('uptime')

    await update.message.reply_text(result)


async def get_df(update, context):

    result = ssh_command('df -h')

    await update.message.reply_text(result)


async def get_free(update, context):

    result = ssh_command('free -h')

    await update.message.reply_text(result)


async def get_mpstat(update, context):

    result = ssh_command('mpstat')

    await update.message.reply_text(result)


async def get_w(update, context):

    result = ssh_command('w')

    await update.message.reply_text(result)


async def get_auths(update, context):

    result = ssh_command('last -n 10')

    await update.message.reply_text(result)


async def get_critical(update, context):

    result = ssh_command('journalctl -p crit -n 5')

    await update.message.reply_text(result)


async def get_ps(update, context):

    result = ssh_command('ps aux')

    await send_large_message(update, result)


async def get_ss(update, context):

    result = ssh_command('ss -tuln')

    await update.message.reply_text(result)


async def get_services(update, context):

    result = ssh_command(
        'systemctl list-units --type=service'
    )

    await send_large_message(update, result)


async def get_apt_list(update, context):

    chat_id = update.message.chat_id

    user_state[chat_id] = 'apt'

    await update.message.reply_text(
        'Введите название пакета или напишите ALL'
    )


async def get_repl_logs(update, context):

    command = """docker exec pg_master /bin/sh -c "tail -n 50 /var/lib/postgresql/19/docker/log/postgresql.log | grep -E 'replication|START_REPLICATION|IDENTIFY_SYSTEM|BASE_BACKUP'" """

    result, error, exit_code = ssh_command(command)

    if exit_code == 0:
        await send_large_message(update, result)
    else:
        await update.message.reply_text('Ошибка получения логов репликации')

async def get_emails(update, context):

    result = db_query(
        "SELECT email FROM emails"
    )

    text = "\n".join(
        row[0] for row in result
    )

    await send_large_message(update, text)


async def get_phone_numbers(update, context):

    result = db_query(
        "SELECT phone FROM phones"
    )

    text = "\n".join(
        row[0] for row in result
    )

    await send_large_message(update, text)


def main():

    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler('start', start))

    app.add_handler(
        CommandHandler('find_email', find_email)
    )

    app.add_handler(
        CommandHandler('find_phone_number', find_phone)
    )

    app.add_handler(
        CommandHandler('verify_password', verify_password)
    )

    app.add_handler(
        CommandHandler('get_release', get_release)
    )

    app.add_handler(
        CommandHandler('get_uname', get_uname)
    )

    app.add_handler(
        CommandHandler('get_uptime', get_uptime)
    )

    app.add_handler(
        CommandHandler('get_df', get_df)
    )

    app.add_handler(
        CommandHandler('get_free', get_free)
    )

    app.add_handler(
        CommandHandler('get_mpstat', get_mpstat)
    )

    app.add_handler(
        CommandHandler('get_w', get_w)
    )

    app.add_handler(
        CommandHandler('get_auths', get_auths)
    )

    app.add_handler(
        CommandHandler('get_critical', get_critical)
    )

    app.add_handler(
        CommandHandler('get_ps', get_ps)
    )

    app.add_handler(
        CommandHandler('get_ss', get_ss)
    )

    app.add_handler(
        CommandHandler('get_apt_list', get_apt_list)
    )

    app.add_handler(
        CommandHandler('get_services', get_services)
    )

    app.add_handler(
        CommandHandler(
            'get_repl_logs',
            get_repl_logs
        )
    )

    app.add_handler(
        CommandHandler(
            'get_emails',
            get_emails
        )
    )

    app.add_handler(
        CommandHandler(
            'get_phone_numbers',
            get_phone_numbers
        )
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            message
        )
    )

    print('Бот запущен')

    app.run_polling()


main()

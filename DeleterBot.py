import os
import zipfile
import telebot
from collections import defaultdict

bot = telebot.TeleBot("8297264058:AAHL1nYSh4w68DevFBFZx1MYQQ8YvUmYI30")

# Храним данные пользователей
user_data = defaultdict(dict)


@bot.message_handler(commands=['start'])
def send_welcome(message):
    bot.reply_to(message, "🔍 Привет! Я бот для фильтрации строк.\n\n"
                          "1. Сначала отправь мне ZIP-архив с TXT-файлами\n"
                          "2. Затем отправь TXT-файл для фильтрации\n"
                          "3. Я удалю из него строки, которые есть в архиве\n\n"
                          "ℹ️ Максимальный размер архива - 20 МБ")


@bot.message_handler(content_types=['document'],
                     func=lambda m: m.document.file_name and m.document.file_name.lower().endswith('.zip'))
def handle_archive(message):
    try:
        if user_data[message.chat.id].get('archive'):
            bot.reply_to(message, "⚠️ Вы уже отправили архив. Отправьте теперь TXT-файл для фильтрации")
            return

        file_info = bot.get_file(message.document.file_id)
        downloaded_file = bot.download_file(file_info.file_path)

        archive_path = f"archive_{message.chat.id}.zip"
        with open(archive_path, 'wb') as f:
            f.write(downloaded_file)

        # Проверяем архив
        try:
            with zipfile.ZipFile(archive_path) as z:
                txt_files = [f for f in z.namelist() if f.lower().endswith('.txt')]
                if not txt_files:
                    os.remove(archive_path)
                    bot.reply_to(message, "❌ В архиве не найдено TXT-файлов")
                    return

        except zipfile.BadZipFile:
            os.remove(archive_path)
            bot.reply_to(message, "❌ Это невалидный ZIP-архив")
            return

        user_data[message.chat.id]['archive'] = archive_path
        bot.reply_to(message, "✅ Архив успешно получен. Теперь отправьте TXT-файл для фильтрации")

    except Exception as e:
        bot.reply_to(message, f"❌ Ошибка: {str(e)}")


@bot.message_handler(content_types=['document'],
                     func=lambda m: m.document.file_name and m.document.file_name.lower().endswith('.txt'))
def handle_txt(message):
    try:
        if not user_data[message.chat.id].get('archive'):
            bot.reply_to(message, "❌ Сначала отправьте ZIP-архив")
            return

        if user_data[message.chat.id].get('txt_file'):
            bot.reply_to(message, "⚠️ Вы уже отправили TXT-файл. Используйте /reset чтобы начать заново")
            return

        file_info = bot.get_file(message.document.file_id)
        downloaded_file = bot.download_file(file_info.file_path)

        txt_path = f"input_{message.chat.id}.txt"
        with open(txt_path, 'wb') as f:
            f.write(downloaded_file)

        user_data[message.chat.id]['txt_file'] = txt_path
        process_files(message.chat.id)

    except Exception as e:
        bot.reply_to(message, f"❌ Ошибка: {str(e)}")


def process_files(chat_id):
    try:
        archive_path = user_data[chat_id]['archive']
        txt_path = user_data[chat_id]['txt_file']

        # Собираем все строки из архива
        archive_lines = set()
        with zipfile.ZipFile(archive_path) as z:
            for filename in z.namelist():
                if filename.lower().endswith('.txt'):
                    with z.open(filename) as f:
                        lines = f.read().decode('utf-8').splitlines()
                        archive_lines.update(line.strip() for line in lines if line.strip())

        # Читаем строки из TXT-файла
        with open(txt_path, 'r', encoding='utf-8') as f:
            txt_lines = [line.strip() for line in f if line.strip()]

        # Фильтруем строки
        unique_lines = [line for line in txt_lines if line not in archive_lines]

        if not unique_lines:
            bot.send_message(chat_id, "ℹ️ Все строки из файла присутствуют в архиве. Нет уникальных строк.")
            return

        # Сохраняем результат
        result_path = f"result_{chat_id}.txt"
        with open(result_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(unique_lines))

        # Отправляем результат
        with open(result_path, 'rb') as f:
            bot.send_document(
                chat_id,
                f,
                caption=f"✅ Готово!\n"
                        f"• Строк в архиве: {len(archive_lines)}\n"
                        f"• Строк в файле: {len(txt_lines)}\n"
                        f"• Уникальных строк: {len(unique_lines)}"
            )

    except Exception as e:
        bot.send_message(chat_id, f"❌ Ошибка обработки: {str(e)}")
    finally:
        cleanup(chat_id)


@bot.message_handler(commands=['reset'])
def reset(message):
    cleanup(message.chat.id)
    bot.reply_to(message, "♻️ Все данные сброшены. Можете начать заново")


def cleanup(chat_id):
    """Удаляет все временные файлы"""
    files = [
        user_data[chat_id].get('archive'),
        user_data[chat_id].get('txt_file'),
        f"result_{chat_id}.txt"
    ]

    for file in files:
        if file and os.path.exists(file):
            os.remove(file)

    if chat_id in user_data:
        del user_data[chat_id]


if __name__ == '__main__':
    print("Бот запущен и готов к работе...")
    bot.polling(none_stop=True)
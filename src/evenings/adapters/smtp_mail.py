"""Почта через SMTP (ЛР 6А, шаг 7). smtplib блокирует — поток:

цикл обработчика остаётся свободным.
"""

import asyncio
import smtplib
from email.message import EmailMessage


class SmtpMail:
    def __init__(self, host: str, port: int, sender: str = "noreply@evenings.example") -> None:
        self._host, self._port, self._sender = host, port, sender

    async def send(self, to: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["Subject"], message["From"], message["To"] = subject, self._sender, to
        message.set_content(body)
        await asyncio.to_thread(self._send, message)

    def _send(self, message: EmailMessage) -> None:
        # Поднимает подклассы OSError: отказ соединения, таймаут,
        # неизвестный хост — и все smtplib.SMTPException
        with smtplib.SMTP(self._host, self._port, timeout=2) as smtp:
            smtp.send_message(message)

from django.db import models

class Message(models.Model):
    SOURCE_CHOICES = [
        ('email', 'Email'),
        ('whatsapp', 'WhatsApp'),
        ('linkedin', 'LinkedIn'),
        ('instagram', 'Instagram'),
    ]

    source = models.CharField(max_length=50, choices=SOURCE_CHOICES)
    sender = models.CharField(max_length=100)
    content = models.TextField()
    ai_reply = models.TextField(blank=True, null=True)
    is_important = models.BooleanField(null=True, blank=True)
    full_content = models.TextField(blank=True, null=True)
    gmail_message_id = models.CharField(max_length=100, blank=True, null=True, unique=True)
    gmail_thread_id = models.CharField(max_length=100, blank=True, null=True)
    replied = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.sender} ({self.source})"

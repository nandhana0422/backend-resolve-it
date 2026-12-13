from django.conf import settings
from django.db import models
from django.utils import timezone


class Category(models.Model):
    category_name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        db_table = "categories"
        ordering = ["category_name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.category_name


class Status(models.TextChoices):
    SUBMITTED = "submitted", "Submitted"
    UNDER_REVIEW = "under_review", "Under Review"
    IN_PROGRESS = "in_progress", "In Progress"
    RESOLVED = "resolved", "Resolved"
    REJECTED = "rejected", "Rejected"


# "Pending" on the dashboards means no action has started yet.
PENDING_STATUSES = [Status.SUBMITTED, Status.UNDER_REVIEW]

# Which status an administrator may move a complaint to.
TRANSITIONS = {
    Status.SUBMITTED: [Status.UNDER_REVIEW, Status.IN_PROGRESS, Status.RESOLVED, Status.REJECTED],
    Status.UNDER_REVIEW: [Status.IN_PROGRESS, Status.RESOLVED, Status.REJECTED],
    Status.IN_PROGRESS: [Status.RESOLVED, Status.REJECTED],
    Status.RESOLVED: [Status.IN_PROGRESS],  # reopen
    Status.REJECTED: [Status.UNDER_REVIEW],  # reconsider
}


class Complaint(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="complaints")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="complaints")
    title = models.CharField(max_length=200)
    description = models.TextField()
    complaint_date = models.DateField(default=timezone.localdate)
    attachment = models.FileField(upload_to="complaints/%Y/%m/", blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUBMITTED, db_index=True)
    admin_remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "complaints"
        ordering = ["-created_at", "-id"]

    @property
    def complaint_id(self):
        return f"CMP-{self.pk:06d}"

    def __str__(self):
        return f"{self.complaint_id}: {self.title}"


class ComplaintHistory(models.Model):
    complaint = models.ForeignKey(Complaint, on_delete=models.CASCADE, related_name="history")
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="updated_by",
        related_name="status_updates",
    )
    old_status = models.CharField(max_length=20, choices=Status.choices, blank=True)
    new_status = models.CharField(max_length=20, choices=Status.choices)
    remarks = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "complaint_history"
        ordering = ["updated_at", "id"]
        verbose_name_plural = "complaint history"

import os

from django.core.validators import FileExtensionValidator
from django.utils import timezone
from rest_framework import serializers

from .models import TRANSITIONS, Category, Complaint, ComplaintHistory, Status

MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "category_name", "description"]


class HistorySerializer(serializers.ModelSerializer):
    updated_by_name = serializers.CharField(source="updated_by.username", read_only=True, default=None)
    old_status_display = serializers.CharField(source="get_old_status_display", read_only=True)
    new_status_display = serializers.CharField(source="get_new_status_display", read_only=True)

    class Meta:
        model = ComplaintHistory
        fields = [
            "id", "old_status", "old_status_display", "new_status", "new_status_display",
            "remarks", "updated_by_name", "updated_at",
        ]


class ComplaintSerializer(serializers.ModelSerializer):
    complaint_id = serializers.CharField(read_only=True)
    category_name = serializers.CharField(source="category.category_name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    user_name = serializers.CharField(source="user.username", read_only=True)
    user_email = serializers.CharField(source="user.email", read_only=True)
    user_phone = serializers.CharField(source="user.phone", read_only=True)
    attachment = serializers.FileField(
        write_only=True,
        required=False,
        validators=[FileExtensionValidator(["pdf", "png", "jpg", "jpeg", "docx", "txt"])],
    )
    attachment_name = serializers.SerializerMethodField()

    class Meta:
        model = Complaint
        fields = [
            "id", "complaint_id", "title", "category", "category_name", "description",
            "complaint_date", "attachment", "attachment_name", "status", "status_display",
            "admin_remarks", "user_name", "user_email", "user_phone", "created_at", "updated_at",
        ]
        read_only_fields = ["status", "admin_remarks", "created_at", "updated_at"]

    def get_attachment_name(self, obj):
        return os.path.basename(obj.attachment.name) if obj.attachment else None

    def validate_complaint_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("The complaint date cannot be in the future.")
        return value

    def validate_attachment(self, value):
        if value.size > MAX_ATTACHMENT_BYTES:
            raise serializers.ValidationError("The attachment must be 5 MB or smaller.")
        return value


class ComplaintDetailSerializer(ComplaintSerializer):
    history = HistorySerializer(many=True, read_only=True)
    allowed_statuses = serializers.SerializerMethodField()

    class Meta(ComplaintSerializer.Meta):
        fields = ComplaintSerializer.Meta.fields + ["history", "allowed_statuses"]

    def get_allowed_statuses(self, obj):
        return [{"value": s.value, "label": s.label} for s in TRANSITIONS[obj.status]]


class StatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Status.choices)
    remarks = serializers.CharField(required=False, allow_blank=True, default="", max_length=2000)

    def validate(self, attrs):
        complaint = self.context["complaint"]
        new, remarks = attrs["status"], attrs["remarks"]
        if new == complaint.status:
            if not remarks:
                raise serializers.ValidationError({"remarks": "Add remarks or choose a different status."})
        elif new not in TRANSITIONS[complaint.status]:
            raise serializers.ValidationError(
                {"status": f"Cannot change from {complaint.get_status_display()} to {Status(new).label}."}
            )
        if new == Status.REJECTED and not remarks:
            raise serializers.ValidationError({"remarks": "A reason is required to reject a complaint."})
        return attrs

import os
import re

from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole

from .models import PENDING_STATUSES, Category, Complaint, ComplaintHistory, Status
from .serializers import (
    CategorySerializer,
    ComplaintDetailSerializer,
    ComplaintSerializer,
    StatusUpdateSerializer,
)


def complaints_for(user):
    """Admins see everything; users see only their own complaints."""
    complaints = Complaint.objects.select_related("user", "category")
    return complaints if user.is_admin else complaints.filter(user=user)


class CategoryListView(generics.ListAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    pagination_class = None


class ComplaintListCreateView(generics.ListCreateAPIView):
    serializer_class = ComplaintSerializer

    def get_queryset(self):
        complaints = complaints_for(self.request.user)
        params = self.request.query_params

        status = params.get("status", "")
        if status == "pending":
            complaints = complaints.filter(status__in=PENDING_STATUSES)
        elif status:
            complaints = complaints.filter(status=status)

        category = params.get("category", "")
        if category.isdecimal():
            complaints = complaints.filter(category_id=int(category))

        search = params.get("search", "").strip()
        if search:
            query = (
                Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(user__username__icontains=search)
                | Q(user__email__icontains=search)
            )
            match = re.fullmatch(r"(?:CMP-)?([0-9]{1,12})", search, re.IGNORECASE)
            if match:
                query |= Q(pk=int(match.group(1)))
            complaints = complaints.filter(query)
        return complaints

    @transaction.atomic
    def perform_create(self, serializer):
        if self.request.user.is_admin:
            raise PermissionDenied("Administrators manage complaints but do not submit them.")
        complaint = serializer.save(user=self.request.user)
        ComplaintHistory.objects.create(complaint=complaint, new_status=complaint.status)


class ComplaintDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = ComplaintDetailSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        return complaints_for(self.request.user).prefetch_related("history__updated_by")

    def perform_update(self, serializer):
        complaint = serializer.instance
        if complaint.user_id != self.request.user.id or complaint.status != Status.SUBMITTED:
            raise PermissionDenied("Only your own complaints that are not yet reviewed can be edited.")
        serializer.save()


class ComplaintStatusView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        with transaction.atomic():
            complaint = get_object_or_404(Complaint.objects.select_for_update(), pk=pk)
            serializer = StatusUpdateSerializer(data=request.data, context={"complaint": complaint})
            serializer.is_valid(raise_exception=True)
            old_status = complaint.status
            complaint.status = serializer.validated_data["status"]
            complaint.admin_remarks = serializer.validated_data["remarks"]
            complaint.save()
            ComplaintHistory.objects.create(
                complaint=complaint,
                updated_by=request.user,
                old_status=old_status,
                new_status=complaint.status,
                remarks=complaint.admin_remarks,
            )
        return Response(ComplaintDetailSerializer(complaint).data)


class AttachmentView(APIView):
    def get(self, request, pk):
        complaint = get_object_or_404(complaints_for(request.user), pk=pk)
        if not complaint.attachment:
            raise Http404("This complaint has no attachment.")
        return FileResponse(
            complaint.attachment.open("rb"),
            as_attachment=True,
            filename=os.path.basename(complaint.attachment.name),
        )

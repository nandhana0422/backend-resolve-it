from django.contrib import admin

from .models import Category, Complaint, ComplaintHistory


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["category_name", "description"]


class HistoryInline(admin.TabularInline):
    model = ComplaintHistory
    extra = 0
    can_delete = False
    readonly_fields = ["updated_by", "old_status", "new_status", "remarks", "updated_at"]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = ["complaint_id", "title", "user", "category", "status", "created_at"]
    list_filter = ["status", "category"]
    search_fields = ["title", "user__email"]
    exclude = ["attachment"]
    # Status is changed in the React admin pages so that history is always recorded.
    readonly_fields = ["user", "status", "admin_remarks"]
    inlines = [HistoryInline]

    def has_add_permission(self, request):
        return False

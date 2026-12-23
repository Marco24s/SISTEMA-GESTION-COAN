"""CASOS FMS: isolated records with the exterior workflow and presentation."""
from django.shortcuts import get_object_or_404
from django import forms

from .models import (
    ForeignProvisionRequest,
    ForeignTenderProcess,
    ForeignTenderPurchaseOrder,
    ForeignTenderRequirement,
    ForeignTenderUpdate,
)
from . import views as exterior


class FMSTenderProcessForm(exterior.ForeignTenderProcessForm):
    reported_uncommitted_amount = forms.DecimalField(
        label="Saldo sin comprometer informado por el destino",
        required=False,
        min_value=0,
        decimal_places=2,
        max_digits=18,
    )
    loa_signed_date = forms.DateField(
        label="LOA firmada",
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )
    status = forms.ChoiceField(
        label="Estado",
        choices=[
            ("INICIADO", "Iniciado"),
            ("EN_EVALUACION", "En proceso"),
            ("FINALIZADO", "Finalizado"),
        ],
    )
    currency = forms.ChoiceField(
        label="Moneda unica del proceso",
        choices=[choice for choice in ForeignTenderProcess.CURRENCY_CHOICES if choice[0] != "OTRA"],
    )

    class Meta(exterior.ForeignTenderProcessForm.Meta):
        fields = [
            field for field in exterior.ForeignTenderProcessForm.Meta.fields
            if field not in {
                "received",
                "process_type",
                "has_oca",
                "custom_currency",
                "awarded_amount",
                "allocation_gfh",
                "receipt_percentage",
            }
        ]
        fields.insert(fields.index("evaluation_amount") + 1, "loa_signed_date")
        fields.insert(fields.index("loa_signed_date") + 1, "reported_uncommitted_amount")


class FMSUpdateForm(exterior.ForeignTenderUpdateForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["document_type"].choices = ForeignTenderUpdate.DOCUMENT_TYPE_CHOICES


class FMSRequirementForm(exterior.ForeignTenderRequirementForm):
    is_active = forms.TypedChoiceField(
        label="Estado",
        choices=[("True", "Activo"), ("False", "Inactivo")],
        coerce=lambda value: value == "True",
        required=True,
    )
    receipt_percentage = forms.DecimalField(
        label="Porcentaje de recepción",
        required=False,
        min_value=0,
        max_value=100,
        decimal_places=2,
        max_digits=5,
        widget=forms.NumberInput(attrs={"min": "0", "max": "100", "step": "0.01", "placeholder": "0 a 100"}),
    )
    accrued_amount = forms.DecimalField(
        label="Monto devengado",
        required=False,
        min_value=0,
        decimal_places=2,
        max_digits=18,
    )

    class Meta(exterior.ForeignTenderRequirementForm.Meta):
        fields = exterior.ForeignTenderRequirementForm.Meta.fields + [
            "receipt_percentage",
            "accrued_amount",
            "is_active",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["requested_amount"].label = "Monto asignado"


class FMSTenderDashboardView(exterior.ForeignTenderDashboardView):
    template_name = "licitaciones/fms_dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        processes = list(ForeignTenderProcess.objects.filter(module="FMS", is_active=True).prefetch_related("requirements", "updates"))
        context.update({"processes": processes, "total_count": len(processes), "active_count": len(processes),
                        "awarded_count": sum(p.status == "ADJUDICADO" for p in processes),
                        "pending_count": sum(p.status not in {"ADJUDICADO", "FINALIZADO", "FRACASADO", "DEJADO_SIN_EFECTO"} for p in processes)})
        context.update({
            "initiated_count": sum(p.status == "INICIADO" for p in processes),
            "in_progress_count": sum(p.status == "EN_EVALUACION" for p in processes),
            "finished_count": sum(p.status == "FINALIZADO" for p in processes),
        })
        context["totals_by_currency"] = []
        return context


class FMSProcessListView(exterior.ForeignTenderProcessListView):
    template_name = "licitaciones/fms_list.html"
    module = "FMS"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["status_choices"] = FMSTenderProcessForm.base_fields["status"].choices
        return context


class FMSProcessHistoryView(exterior.ForeignTenderProcessHistoryView):
    template_name = "licitaciones/fms_history.html"
    module = "FMS"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["status_choices"] = FMSTenderProcessForm.base_fields["status"].choices
        return context


class FMSProcessCreateView(exterior.ForeignTenderProcessCreateView):
    template_name = "licitaciones/fms_form.html"
    form_class = FMSTenderProcessForm
    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["process_number"].label = "CASO"
        form.fields["expediente"].label = "Objeto"
        form.fields["expediente"].widget.attrs["placeholder"] = "Ej.: Repuestos H-3, Sonoboyas"
        form.fields["expediente"].help_text = "Indique brevemente el objeto del caso FMS."
        form.fields["evaluation_amount"].label = "Monto del Caso"
        return form
    def form_valid(self, form):
        form.instance.module = "FMS"
        form.instance.has_oca = False
        return super().form_valid(form)


class FMSProcessUpdateView(exterior.ForeignTenderProcessUpdateView):
    template_name = "licitaciones/fms_form.html"
    form_class = FMSTenderProcessForm
    def get_queryset(self): return ForeignTenderProcess.objects.filter(module="FMS")
    def form_valid(self, form):
        form.instance.has_oca = False
        return super().form_valid(form)
    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["process_number"].label = "CASO"
        form.fields["expediente"].label = "Objeto"
        form.fields["expediente"].widget.attrs["placeholder"] = "Ej.: Repuestos H-3, Sonoboyas"
        form.fields["expediente"].help_text = "Indique brevemente el objeto del caso FMS."
        form.fields["evaluation_amount"].label = "Monto del Caso"
        return form


class FMSProcessDetailView(exterior.ForeignTenderProcessDetailView):
    template_name = "licitaciones/fms_detail.html"
    def get_queryset(self):
        return ForeignTenderProcess.objects.filter(module="FMS").select_related("created_by").prefetch_related(
            "requirements__unit",
            "purchase_orders__provision_requests",
            "updates__created_by",
        )


class FMSArchiveToggleView(exterior.ForeignTenderArchiveToggleView):
    def post(self, request, pk):
        process = get_object_or_404(ForeignTenderProcess, pk=pk, module="FMS")
        process.is_active = not process.is_active
        process.save(update_fields=["is_active", "updated_at"])
        if process.is_active:
            exterior.messages.success(request, "Caso FMS reactivado correctamente.")
            return exterior.redirect(process.get_absolute_url())
        exterior.messages.success(request, "Caso FMS archivado correctamente.")
        return exterior.redirect("licitaciones:fms_history")


class FMSRequirementCreateView(exterior.ForeignTenderRequirementCreateView):
    template_name = "licitaciones/fms_child_form.html"
    form_class = FMSRequirementForm
    def dispatch(self, request, *args, **kwargs):
        self.process = get_object_or_404(ForeignTenderProcess, pk=kwargs["process_pk"], module="FMS")
        return super(exterior.ForeignTenderRequirementCreateView, self).dispatch(request, *args, **kwargs)


class FMSRequirementUpdateView(exterior.ForeignTenderRequirementUpdateView):
    template_name = "licitaciones/fms_child_form.html"
    form_class = FMSRequirementForm
    def get_queryset(self): return ForeignTenderRequirement.objects.filter(process__module="FMS")


class FMSUpdateCreateView(exterior.ForeignTenderUpdateCreateView):
    template_name = "licitaciones/fms_child_form.html"
    form_class = FMSUpdateForm
    def dispatch(self, request, *args, **kwargs):
        self.process = get_object_or_404(ForeignTenderProcess, pk=kwargs["process_pk"], module="FMS")
        return super(exterior.ForeignTenderUpdateCreateView, self).dispatch(request, *args, **kwargs)


class FMSUpdateUpdateView(exterior.ForeignTenderUpdateUpdateView):
    template_name = "licitaciones/fms_child_form.html"
    form_class = FMSUpdateForm
    def get_queryset(self): return ForeignTenderUpdate.objects.filter(process__module="FMS")


class FMSPurchaseOrderCreateView(exterior.ForeignTenderPurchaseOrderCreateView):
    template_name = "licitaciones/fms_child_form.html"
    def dispatch(self, request, *args, **kwargs):
        self.process = get_object_or_404(ForeignTenderProcess, pk=kwargs["process_pk"], module="FMS")
        return super(exterior.ForeignTenderPurchaseOrderCreateView, self).dispatch(request, *args, **kwargs)


class FMSPurchaseOrderUpdateView(exterior.ForeignTenderPurchaseOrderUpdateView):
    template_name = "licitaciones/fms_child_form.html"
    def get_queryset(self): return ForeignTenderPurchaseOrder.objects.filter(process__module="FMS")


class FMSProvisionCreateView(exterior.ForeignProvisionRequestCreateView):
    template_name = "licitaciones/fms_child_form.html"
    def dispatch(self, request, *args, **kwargs):
        self.purchase_order = get_object_or_404(ForeignTenderPurchaseOrder, pk=kwargs["order_pk"], process__module="FMS")
        if not self.purchase_order.process.has_oca:
            return exterior.redirect(self.purchase_order.process.get_absolute_url())
        return super(exterior.ForeignProvisionRequestCreateView, self).dispatch(request, *args, **kwargs)


class FMSProvisionUpdateView(exterior.ForeignProvisionRequestUpdateView):
    template_name = "licitaciones/fms_child_form.html"
    def get_queryset(self): return ForeignProvisionRequest.objects.filter(purchase_order__process__module="FMS")


class FMSDeleteView(exterior.ForeignTenderDeleteView):
    template_name = "licitaciones/fms_confirm_delete.html"
    def _get_target_object(self, model_type, pk):
        if model_type in {"purchase_order", "provision_request"}:
            return None, None
        obj, label = super()._get_target_object(model_type, pk)
        if obj:
            process = obj if isinstance(obj, ForeignTenderProcess) else getattr(obj, "process", None)
            if process is None and hasattr(obj, "purchase_order"):
                process = obj.purchase_order.process
            if process and process.module != "FMS":
                return None, None
        return obj, label
    def _get_redirect_url(self, obj, model_type):
        return "/licitaciones/fms/procesos/" if model_type == "process" else obj.process.get_absolute_url() if hasattr(obj, "process") else obj.purchase_order.process.get_absolute_url()


def export_fms_excel(request):
    return exterior.export_foreign_tenders_excel(request, module="FMS")

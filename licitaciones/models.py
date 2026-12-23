from datetime import datetime, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.urls import reverse
from django.utils import timezone

from core.models import Unit


def add_business_days(start_dt, n_days):
    """
    Suma n_days días hábiles (lunes a viernes) a start_dt manteniendo la hora.
    Si start_dt cae en fin de semana, se normaliza al lunes siguiente antes de sumar.
    """
    if not start_dt:
        return None
    cur = start_dt
    while cur.weekday() >= 5:
        cur += timedelta(days=1)
    added = 0
    while added < n_days:
        cur += timedelta(days=1)
        if cur.weekday() < 5:
            added += 1
    return cur


class ProcurementDestination(models.Model):
    code = models.CharField(max_length=20, unique=True, verbose_name="Codigo")
    name = models.CharField(max_length=150, verbose_name="Nombre")
    description = models.TextField(blank=True, null=True, verbose_name="Descripcion")
    is_active = models.BooleanField(default=True, verbose_name="Activo")

    class Meta:
        verbose_name = "Destino requirente"
        verbose_name_plural = "Destinos requirentes"
        ordering = ["code"]

    def __str__(self):
        return self.code

    def save(self, *args, **kwargs):
        if self.code:
            self.code = self.code.upper().strip()
        if self.name:
            self.name = self.name.upper().strip()
        super().save(*args, **kwargs)


class TenderProcess(models.Model):
    PROCESS_TYPE_CHOICES = [
        ("PUBLICA", "Licitacion Publica"),
        ("PRIVADA", "Licitacion Privada"),
        ("CONTRATACION_DIRECTA", "Contratacion Directa"),
        ("OTRO", "Otro"),
    ]

    STATUS_CHOICES = [
        ("PUBLICADO", "Publicado"),
        ("EN_VISTA", "En vista"),
        ("EN_EVALUACION", "Evaluacion / apertura"),
        ("PREADJUDICADO_DISPONIBLE", "Preadjudicado / Disponible para adjudicar"),
        ("ADJUDICADO", "Adjudicado"),
        ("FRACASADO", "Fracasado"),
        ("DESIERTO", "Desierto"),
        ("DEJADO_SIN_EFECTO", "Dejado sin efecto"),
    ]

    CURRENCY_CHOICES = [
        ("ARS", "Pesos"),
        ("USD", "Dolares"),
        ("EUR", "Euros"),
        ("OTRA", "Otra"),
    ]

    CLASSIFICATION_CHOICES = [
        ("", "Sin clasificar"),
        ("REPUESTO", "Repuesto"),
        ("SUPERVIVENCIA", "Supervivencia"),
        ("GRASAS_LUBRICANTES", "Grasas y Lubricantes"),
        ("REPUESTOS_FONDEF", "Repuestos / FONDEF"),
    ]

    CLASSIFICATION_COLORS = {
        "REPUESTO": "#bdd7ee",
        "SUPERVIVENCIA": "#f8cbad",
        "SIN_EFECTO": "#ff0000",
        "GRASAS_LUBRICANTES": "#7030a0",
        "REPUESTOS_FONDEF": "#ffc000",
    }

    CLASSIFICATION_TEXT_COLORS = {
        "SIN_EFECTO": "#ffffff",
        "GRASAS_LUBRICANTES": "#ffffff",
    }

    year = models.PositiveIntegerField(default=2026, verbose_name="Ejercicio / Año")
    unit = models.ForeignKey(
        Unit,
        on_delete=models.PROTECT,
        related_name="tender_processes",
        verbose_name="Destino requirente",
        blank=True,
        null=True,
    )
    destination = models.ForeignKey(
        ProcurementDestination,
        on_delete=models.PROTECT,
        related_name="tender_processes",
        verbose_name="Destino legado",
        blank=True,
        null=True,
    )
    process_number = models.CharField(max_length=60, verbose_name="Numero de proceso")
    expediente = models.CharField(max_length=120, blank=True, null=True, verbose_name="Expediente")
    name = models.CharField(max_length=300, verbose_name="Nombre del proceso")
    process_type = models.CharField(
        max_length=30,
        choices=PROCESS_TYPE_CHOICES,
        default="PRIVADA",
        verbose_name="Tipo de proceso",
    )
    classification = models.CharField(
        max_length=100,
        blank=True,
        default="",
        verbose_name="Clasificacion",
    )
    opening_date = models.DateTimeField(blank=True, null=True, verbose_name="Fecha de apertura")
    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="PUBLICADO",
        verbose_name="Estado",
    )
    amount_ars = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
        verbose_name="Monto en pesos",
    )
    currency = models.CharField(
        max_length=10,
        choices=CURRENCY_CHOICES,
        default="ARS",
        verbose_name="Divisa",
    )
    foreign_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
        verbose_name="Monto en moneda extranjera",
    )
    exchange_rate = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        blank=True,
        null=True,
        verbose_name="Tipo de cambio usado",
    )
    exchange_rate_date = models.DateField(blank=True, null=True, verbose_name="Fecha del tipo de cambio")
    ipp = models.CharField(max_length=50, blank=True, null=True, verbose_name="IPP")
    has_oca = models.BooleanField(blank=True, null=True, verbose_name="OCA")
    source = models.CharField(max_length=150, default="COMPRAR.GOB.AR", verbose_name="Fuente")
    notes = models.TextField(blank=True, null=True, verbose_name="Observaciones")
    is_active = models.BooleanField(default=True, verbose_name="Activo")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="created_tender_processes",
        verbose_name="Creado por",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creado")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Actualizado")

    class Meta:
        verbose_name = "Proceso licitatorio"
        verbose_name_plural = "Procesos licitatorios"
        ordering = ["-year", "unit__name", "-opening_date", "process_number"]
        unique_together = ("year", "process_type", "process_number")

    def __str__(self):
        destination_name = self.unit.name if self.unit else (self.destination.code if self.destination else "SIN_UNIDAD")
        return f"{self.process_number} - {destination_name}"

    def get_status_display(self):
        if self.status == "EN_APERTURA":
            return "En vista"
        return dict(self.STATUS_CHOICES).get(self.status, self.status)

    def save(self, *args, **kwargs):
        if self.status == "EN_APERTURA":
            self.status = "EN_VISTA"
        if self.opening_date and self.opening_date > timezone.now() and self.status in ["EN_VISTA", "EN_APERTURA"]:
            self.status = "PUBLICADO"
        if self.process_number:
            self.process_number = self.process_number.upper().strip()
        if self.expediente:
            self.expediente = self.expediente.upper().strip()
        if self.ipp:
            self.ipp = self.ipp.strip()
        if self.name:
            self.name = self.name.strip()
        super().save(*args, **kwargs)

    @property
    def vista_end_date(self):
        if not self.opening_date:
            return None
        return add_business_days(self.opening_date, 2)

    @property
    def evaluacion_end_date(self):
        if not self.opening_date:
            return None
        return add_business_days(self.opening_date, 7)

    def get_opening_stage_info(self, now=None):
        if not self.opening_date:
            return None
        if now is None:
            now = timezone.now()

        t0 = self.opening_date
        t_vista = self.vista_end_date
        t_eval = self.evaluacion_end_date

        if now < t0:
            today = timezone.localdate()
            opening_day = timezone.localtime(t0).date()
            days_until = (opening_day - today).days
            if days_until == 0:
                return {
                    "stage": "UPCOMING",
                    "label": "Abre hoy",
                    "badge_class": "text-bg-warning",
                    "days": 0,
                }
            return {
                "stage": "UPCOMING",
                "label": f"En {days_until} dia" if days_until == 1 else f"En {days_until} dias",
                "badge_class": "text-bg-info" if days_until <= 7 else "text-bg-light border",
                "days": days_until,
            }

        if now < t_vista:
            return {
                "stage": "EN_VISTA",
                "label": "En vista",
                "badge_class": "text-bg-primary",
                "days": 0,
                "end_date": t_vista,
            }

        if now < t_eval:
            return {
                "stage": "EN_EVALUACION",
                "label": "Evaluacion / apertura",
                "badge_class": "text-bg-warning text-dark",
                "days": 0,
                "end_date": t_eval,
            }

        today = timezone.localdate()
        eval_day = timezone.localtime(t_eval).date()
        days_late = (today - eval_day).days
        if days_late <= 0:
            label = "Vencida hoy"
        elif days_late == 1:
            label = "Vencida hace 1 dia"
        else:
            label = f"Vencida hace {days_late} dias"

        return {
            "stage": "OVERDUE",
            "label": label,
            "badge_class": "text-bg-danger",
            "days": -max(1, days_late),
            "end_date": t_eval,
        }

    def get_absolute_url(self):
        return reverse("licitaciones:process_list")

    def get_classification_display(self):
        choices_dict = dict(self.CLASSIFICATION_CHOICES)
        return choices_dict.get(self.classification, self.classification or "-")

    @property
    def operational_group(self):
        if self.status == "ADJUDICADO":
            return "ADJUDICADO"
        if self.status in ["PREADJUDICADO", "DISPONIBLE_ADJUDICAR", "PREADJUDICADO_DISPONIBLE"]:
            return "DISPONIBLE"
        if self.status in ["FRACASADO", "DESIERTO", "DEJADO_SIN_EFECTO"]:
            return "SIN_EFECTO"
        return "EN_PROCESO"

    @property
    def classification_color(self):
        return self.CLASSIFICATION_COLORS.get(self.classification, "#e5e7eb")

    @property
    def classification_text_color(self):
        return self.CLASSIFICATION_TEXT_COLORS.get(self.classification, "#111827")

    @property
    def display_amount(self):
        if self.currency != "ARS" and self.foreign_amount is not None:
            return self.foreign_amount
        if self.amount_ars is not None:
            return self.amount_ars
        if self.foreign_amount is not None:
            return self.foreign_amount
        return None


def sync_tender_opening_statuses():
    """
    Sincroniza automáticamente en la base de datos el estado de licitaciones nacionales activas:
      - Al llegar la fecha de apertura: pasa de PUBLICADO a EN_VISTA (por 48 hs hábiles).
      - Pasadas las 48 hs hábiles: pasa a EN_EVALUACION (por 120 hs / 5 días hábiles).
    No altera procesos preadjudicados, adjudicados o dados de baja.
    """
    now = timezone.now()
    # 1. De PUBLICADO a EN_VISTA o EN_EVALUACION si ya abrió
    publicados = TenderProcess.objects.filter(
        is_active=True,
        status="PUBLICADO",
        opening_date__isnull=False,
        opening_date__lte=now,
    )
    for p in publicados:
        vista_end = p.vista_end_date
        if vista_end and now < vista_end:
            p.status = "EN_VISTA"
        else:
            p.status = "EN_EVALUACION"
        p.save(update_fields=["status"])

    # 2. De EN_VISTA a EN_EVALUACION si expiraron las 48 hs hábiles
    en_vista = TenderProcess.objects.filter(
        is_active=True,
        status__in=["EN_VISTA", "EN_APERTURA"],
        opening_date__isnull=False,
    )
    for p in en_vista:
        vista_end = p.vista_end_date
        if vista_end and now >= vista_end:
            p.status = "EN_EVALUACION"
            p.save(update_fields=["status"])


class ForeignTenderProcess(models.Model):
    MODULE_CHOICES = [("EXTERIOR", "Licitaciones en el Exterior"), ("FMS", "CASOS FMS")]
    PROCESS_TYPE_CHOICES = TenderProcess.PROCESS_TYPE_CHOICES
    CURRENCY_CHOICES = [
        ("USD", "Dolares"),
        ("EUR", "Euros"),
        ("ARS", "Pesos"),
        ("OTRA", "Otra"),
    ]
    STATUS_CHOICES = [
        ("INICIADO", "Iniciado"),
        ("EN_EVALUACION", "En evaluacion"),
        ("DICTAMEN_EMITIDO", "Dictamen emitido"),
        ("DISPONIBLE_PARA_ADJUDICAR", "Disponible para adjudicar"),
        ("PENDIENTE_ASIGNACION", "Pendiente de asignacion"),
        ("ADJUDICADO", "Adjudicado"),
        ("EN_RECEPCION", "En recepcion"),
        ("FINALIZADO", "Finalizado"),
        ("FRACASADO", "Fracasado"),
        ("DEJADO_SIN_EFECTO", "Dejado sin efecto"),
    ]

    module = models.CharField(max_length=10, choices=MODULE_CHOICES, default="EXTERIOR", db_index=True)
    year = models.PositiveIntegerField(default=2026, verbose_name="Ejercicio / Año")
    process_number = models.CharField(max_length=60, verbose_name="Licitacion")
    expediente = models.CharField(max_length=150, blank=True, verbose_name="Objeto / Expediente")
    process_type = models.CharField(
        max_length=30,
        choices=PROCESS_TYPE_CHOICES,
        default="PUBLICA",
        verbose_name="Tipo de proceso",
    )
    has_oca = models.BooleanField(blank=True, null=True, verbose_name="OCA")
    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="INICIADO",
        verbose_name="Estado",
    )
    currency = models.CharField(
        max_length=10,
        choices=CURRENCY_CHOICES,
        default="USD",
        verbose_name="Moneda unica del proceso",
    )
    custom_currency = models.CharField(
        max_length=30,
        blank=True,
        verbose_name="Nombre de otra moneda",
    )
    evaluation_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
        verbose_name="Monto del dictamen de evaluacion / adjudicacion",
    )
    awarded_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
        verbose_name="Monto asignado en adjudicacion",
    )
    allocation_gfh = models.TextField(blank=True, verbose_name="GFH de asignacion")
    loa_signed_date = models.DateField(blank=True, null=True, verbose_name="LOA firmada")
    reported_uncommitted_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
        verbose_name="Saldo sin comprometer informado por el destino",
    )
    incoterm = models.CharField(max_length=30, blank=True, verbose_name="Incoterm")
    saimb_number = models.CharField(max_length=30, blank=True, verbose_name="SAIMB Nro.")
    received = models.BooleanField(blank=True, null=True, verbose_name="Recibido")
    receipt_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        blank=True,
        null=True,
        verbose_name="Porcentaje de recepción",
    )
    notes = models.TextField(blank=True, verbose_name="Observaciones generales")
    is_active = models.BooleanField(default=True, verbose_name="Activo")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="created_foreign_tender_processes",
        verbose_name="Creado por",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creado")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Actualizado")

    class Meta:
        verbose_name = "Licitacion en el exterior"
        verbose_name_plural = "Licitaciones en el exterior"
        ordering = ["-year", "process_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["year", "process_type", "process_number"],
                name="unique_foreign_tender_year_type_number",
            )
        ]

    def __str__(self):
        return f"{self.process_number} ({self.year})"

    @property
    def status_label(self):
        if self.module == "FMS" and self.status == "EN_EVALUACION":
            return "En proceso"
        return self.get_status_display()

    def clean(self):
        errors = {}
        if self.currency == "OTRA" and not self.custom_currency.strip():
            errors["custom_currency"] = "Indique el nombre de la moneda."
        if self.currency != "OTRA":
            self.custom_currency = ""
        for field_name in ("evaluation_amount", "awarded_amount"):
            value = getattr(self, field_name)
            if value is not None and value < 0:
                errors[field_name] = "El monto no puede ser negativo."
        if self.reported_uncommitted_amount is not None and self.reported_uncommitted_amount < 0:
            errors["reported_uncommitted_amount"] = "El monto no puede ser negativo."
        if self.has_oca:
            self.received = None
        if self.receipt_percentage is not None and not 0 <= self.receipt_percentage <= 100:
            errors["receipt_percentage"] = "El porcentaje debe estar entre 0 y 100."
        if self.module == "FMS" and self.pk and self.evaluation_amount is not None:
            committed = sum((requirement.committed_amount for requirement in ForeignTenderRequirement.objects.filter(process_id=self.pk)), start=Decimal("0.00"))
            if committed > self.evaluation_amount:
                errors["evaluation_amount"] = "El monto del caso no puede ser menor que el monto comprometido en sus requerimientos."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.process_number:
            self.process_number = self.process_number.upper().strip()
        self.full_clean()
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        if self.module == "FMS":
            return reverse("licitaciones:fms_detail", kwargs={"pk": self.pk})
        return reverse("licitaciones:foreign_detail", kwargs={"pk": self.pk})

    @property
    def currency_label(self):
        if self.currency == "OTRA":
            return self.custom_currency.upper()
        return self.get_currency_display()

    @property
    def currency_symbol(self):
        return {"USD": "USD", "EUR": "EUR", "ARS": "$"}.get(
            self.currency,
            self.custom_currency.upper() or "MON",
        )

    @property
    def requested_amount(self):
        return sum(
            (requirement.requested_amount for requirement in self.requirements.all()),
            start=0,
        )

    @property
    def total_accrued_amount(self):
        return sum(
            (requirement.accrued_amount for requirement in self.requirements.all() if requirement.accrued_amount is not None),
            start=Decimal("0.00"),
        )

    @property
    def overall_receipt_percentage(self):
        requirements = [
            requirement
            for requirement in self.requirements.all()
            if requirement.receipt_percentage is not None
        ]
        if not requirements:
            return None
        total_amount = sum((requirement.requested_amount for requirement in requirements), start=Decimal("0.00"))
        if total_amount == 0:
            return sum((requirement.receipt_percentage for requirement in requirements), start=Decimal("0.00")) / len(requirements)
        weighted_received = sum(
            (requirement.requested_amount * requirement.receipt_percentage for requirement in requirements),
            start=Decimal("0.00"),
        )
        return weighted_received / total_amount

    @property
    def total_committed_amount(self):
        if self.module == "FMS":
            return sum((requirement.committed_amount for requirement in self.requirements.all()), start=Decimal("0.00"))
        return self.requested_amount

    @property
    def unspent_amount(self):
        return self.total_committed_amount - self.total_accrued_amount

    @property
    def uncommitted_amount(self):
        if self.evaluation_amount is None:
            return None
        return self.evaluation_amount - self.total_committed_amount

    @property
    def remaining_amount(self):
        if self.evaluation_amount is None or self.awarded_amount is None:
            return None
        return self.evaluation_amount - self.awarded_amount

    @property
    def total_sp_amount(self):
        return sum(
            (
                sp.amount
                for po in self.purchase_orders.all()
                for sp in po.provision_requests.all()
                if sp.amount is not None
            ),
            start=Decimal("0.00"),
        )

    @property
    def total_sp_count(self):
        return sum(
            len(po.provision_requests.all()) for po in self.purchase_orders.all()
        )

    @property
    def total_po_ceiling_amount(self):
        return sum(
            (po.amount for po in self.purchase_orders.all() if po.amount is not None),
            start=Decimal("0.00"),
        )

    @property
    def committed_po_amount(self):
        if self.has_oca:
            return self.total_sp_amount
        return self.total_po_ceiling_amount

    @property
    def remaining_awarded_amount(self):
        if self.awarded_amount is None:
            return None
        return self.awarded_amount - self.committed_po_amount

    @property
    def latest_update(self):
        return self.updates.order_by("-event_date", "-created_at").first()


class ForeignTenderRequirement(models.Model):
    process = models.ForeignKey(
        ForeignTenderProcess,
        on_delete=models.CASCADE,
        related_name="requirements",
        verbose_name="Licitacion",
    )
    requirement_number = models.CharField(max_length=30, verbose_name="REQ")
    requested_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        verbose_name="Monto del requerimiento",
    )
    receipt_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        blank=True,
        null=True,
        verbose_name="Porcentaje de recepción",
    )
    accrued_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
        verbose_name="Monto devengado",
    )
    is_active = models.BooleanField(default=True, verbose_name="Activo")
    unit = models.ForeignKey(
        Unit,
        on_delete=models.PROTECT,
        related_name="foreign_tender_requirements",
        verbose_name="Taller / destino",
        blank=True,
        null=True,
    )
    workshop = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Taller alternativo",
        help_text="Utilizar solo si el taller no existe entre las unidades.",
    )
    aircraft = models.CharField(max_length=100, blank=True, verbose_name="Aeronave / sistema")
    description = models.TextField(verbose_name="Descripcion")
    notes = models.TextField(blank=True, verbose_name="Observaciones")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Requerimiento exterior"
        verbose_name_plural = "Requerimientos exteriores"
        ordering = ["requirement_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["process", "requirement_number"],
                name="unique_foreign_tender_requirement",
            )
        ]

    def __str__(self):
        return f"REQ {self.requirement_number} - {self.process.process_number}"

    @property
    def committed_amount(self):
        if self.is_active:
            return self.requested_amount or Decimal("0.00")
        return self.accrued_amount or Decimal("0.00")

    def clean(self):
        errors = {}
        if self.requested_amount is not None and self.requested_amount < 0:
            errors["requested_amount"] = "El monto no puede ser negativo."
        if self.receipt_percentage is not None and not 0 <= self.receipt_percentage <= 100:
            errors["receipt_percentage"] = "El porcentaje debe estar entre 0 y 100."
        if self.accrued_amount is not None and self.accrued_amount < 0:
            errors["accrued_amount"] = "El monto devengado no puede ser negativo."
        if self.accrued_amount is not None and self.requested_amount is not None and self.accrued_amount > self.requested_amount:
            errors["accrued_amount"] = "El monto devengado no puede superar el monto asignado al requerimiento."
        if self.process_id and self.process.module == "FMS" and self.requested_amount is not None:
            other_requirements = self.process.requirements.all()
            if self.pk:
                other_requirements = other_requirements.exclude(pk=self.pk)
            committed_total = sum(
                (requirement.committed_amount for requirement in other_requirements),
                start=Decimal("0.00"),
            ) + self.committed_amount
            if self.process.evaluation_amount is not None and committed_total > self.process.evaluation_amount:
                errors["requested_amount"] = "El total comprometido de los requerimientos no puede superar el monto del caso."
        if not self.unit and not self.workshop.strip():
            errors["workshop"] = "Seleccione una unidad o indique el taller."
        if self.process_id and self.requirement_number:
            req_num = self.requirement_number.upper().strip()
            qs = ForeignTenderRequirement.objects.filter(
                process_id=self.process_id,
                requirement_number__iexact=req_num,
            )
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            if qs.exists():
                errors["requirement_number"] = f"Ya existe un requerimiento con el número '{req_num}' en esta licitación."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.requirement_number:
            self.requirement_number = self.requirement_number.upper().strip()
        if self.workshop:
            self.workshop = self.workshop.upper().strip()
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def workshop_label(self):
        return self.unit.name if self.unit else self.workshop


class ForeignTenderPurchaseOrder(models.Model):
    ORDER_TYPE_CHOICES = [
        ("OC", "Orden de Compra (OC)"),
        ("OCA", "Orden de Compra Abierta (OCA)"),
    ]

    process = models.ForeignKey(
        ForeignTenderProcess,
        on_delete=models.CASCADE,
        related_name="purchase_orders",
        verbose_name="Licitacion",
    )
    order_type = models.CharField(
        max_length=10,
        choices=ORDER_TYPE_CHOICES,
        default="OC",
        verbose_name="Tipo",
    )
    order_number = models.CharField(max_length=40, verbose_name="Número de orden")
    supplier = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="Proveedor",
    )
    amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        verbose_name="Monto OC / OCA",
    )
    issue_date = models.DateField(
        blank=True,
        null=True,
        verbose_name="Fecha de emision",
    )
    expiration_date = models.DateField(
        blank=True,
        null=True,
        verbose_name="Fecha de vencimiento",
    )
    saimb_number = models.CharField(
        max_length=60,
        blank=True,
        verbose_name="SAIMB Nro.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Orden de compra exterior"
        verbose_name_plural = "Ordenes de compra exteriores"
        ordering = ["expiration_date", "order_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["process", "order_number"],
                name="unique_foreign_purchase_order",
            )
        ]

    def __str__(self):
        return f"{self.order_number} - {self.process.process_number}"

    def clean(self):
        super().clean()
        if self.amount is not None and self.amount < 0:
            raise ValidationError({"amount": "El monto no puede ser negativo."})

        if self.process_id and self.order_number:
            order_num = self.order_number.upper().strip()
            qs = ForeignTenderPurchaseOrder.objects.filter(
                process_id=self.process_id,
                order_number__iexact=order_num,
            )
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            if qs.exists():
                raise ValidationError({
                    "order_number": f"Ya existe una Orden de Compra con el número '{order_num}' en esta licitación."
                })

        if self.process_id and self.amount is not None:
            evaluation = self.process.evaluation_amount
            if evaluation is not None:
                qs = self.process.purchase_orders.all()
                if self.pk:
                    qs = qs.exclude(pk=self.pk)
                total_other = sum(po.amount for po in qs if po.amount)
                new_total = total_other + self.amount
                if new_total > evaluation:
                    available = evaluation - total_other
                    if available < 0:
                        available = 0
                    raise ValidationError({
                        "amount": f"La suma del monto de las Órdenes de Compra ({new_total}) supera el monto del dictamen de evaluación / adjudicación ({evaluation}). El disponible máximo para esta orden es {available}."
                    })

    @property
    def total_sp_amount(self):
        return sum(
            (sp.amount for sp in self.provision_requests.all() if sp.amount is not None),
            start=Decimal("0.00"),
        )

    @property
    def remaining_sp_amount(self):
        if self.amount is None:
            return None
        return self.amount - self.total_sp_amount

    def save(self, *args, **kwargs):
        if self.process_id and hasattr(self, "process") and self.process:
            self.order_type = "OCA" if self.process.has_oca else "OC"
        if self.order_number:
            self.order_number = self.order_number.upper().strip()
        if self.supplier:
            self.supplier = self.supplier.strip()
        self.full_clean()
        super().save(*args, **kwargs)


class ForeignProvisionRequest(models.Model):
    purchase_order = models.ForeignKey(
        ForeignTenderPurchaseOrder,
        on_delete=models.CASCADE,
        related_name="provision_requests",
        verbose_name="Orden de Compra / OCA",
    )
    sp_number = models.CharField(max_length=40, verbose_name="Nro. SP")
    amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        verbose_name="Monto SP",
    )
    issue_date = models.DateField(blank=True, null=True, verbose_name="Fecha de emision")
    expiration_date = models.DateField(
        blank=True,
        null=True,
        verbose_name="Fecha de vencimiento",
    )
    received = models.BooleanField(
        blank=True,
        null=True,
        verbose_name="Recibido",
    )
    saimb_number = models.CharField(
        max_length=60,
        blank=True,
        verbose_name="SAIMB Nro.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Solicitud de provision"
        verbose_name_plural = "Solicitudes de provision"
        ordering = ["issue_date", "sp_number"]

    def __str__(self):
        return f"SP {self.sp_number} - OC {self.purchase_order.order_number}"

    def clean(self):
        super().clean()
        if self.amount is not None and self.amount < 0:
            raise ValidationError({"amount": "El monto no puede ser negativo."})

        if self.purchase_order_id and self.sp_number:
            sp_num = self.sp_number.upper().strip()
            qs = ForeignProvisionRequest.objects.filter(
                purchase_order_id=self.purchase_order_id,
                sp_number__iexact=sp_num,
            )
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            if qs.exists():
                raise ValidationError({
                    "sp_number": f"Ya existe una Solicitud de Provisión con el número '{sp_num}' en esta orden de compra."
                })

        if self.purchase_order_id and self.amount is not None:
            po_amount = self.purchase_order.amount
            if po_amount is not None:
                qs = self.purchase_order.provision_requests.all()
                if self.pk:
                    qs = qs.exclude(pk=self.pk)
                total_other = sum(sp.amount for sp in qs if sp.amount)
                new_total = total_other + self.amount
                if new_total > po_amount:
                    available = po_amount - total_other
                    if available < 0:
                        available = 0
                    raise ValidationError({
                        "amount": f"La suma de las Solicitudes de Provisión ({new_total}) supera el monto de la Orden de Compra ({po_amount}). El saldo disponible para esta SP es {available}."
                    })

            process = getattr(self.purchase_order, "process", None)
            if process and process.awarded_amount is not None:
                awarded = process.awarded_amount
                qs_process = ForeignProvisionRequest.objects.filter(
                    purchase_order__process=process
                )
                if self.pk:
                    qs_process = qs_process.exclude(pk=self.pk)
                total_other_process = sum(sp.amount for sp in qs_process if sp.amount)
                new_total_process = total_other_process + self.amount
                if new_total_process > awarded:
                    available = awarded - total_other_process
                    if available < 0:
                        available = 0
                    raise ValidationError({
                        "amount": f"La suma de las Solicitudes de Provisión ({new_total_process}) supera el monto asignado en adjudicación ({awarded}). El saldo disponible para esta SP es {available}."
                    })

    def save(self, *args, **kwargs):
        if self.sp_number:
            self.sp_number = self.sp_number.upper().strip()
        self.full_clean()
        super().save(*args, **kwargs)


class ForeignTenderUpdate(models.Model):
    DOCUMENT_TYPE_CHOICES = [
        ("GDE", "GDE"),
        ("GFH", "GFH"),
        ("LOA", "LOA"),
        ("LOR", "LOR"),
        ("NOTA", "Nota"),
        ("DISPOSICION", "Disposicion"),
        ("INFORME", "Informe"),
        ("OTRO", "Otro"),
    ]

    process = models.ForeignKey(
        ForeignTenderProcess,
        on_delete=models.CASCADE,
        related_name="updates",
        verbose_name="Licitacion",
    )
    event_date = models.DateField(verbose_name="Fecha")
    organization = models.CharField(max_length=120, blank=True, verbose_name="Organismo")
    document_type = models.CharField(
        max_length=20,
        choices=DOCUMENT_TYPE_CHOICES,
        default="GFH",
        verbose_name="Tipo de documento",
    )
    document_number = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="Numero de documento",
    )
    description = models.TextField(verbose_name="Novedad / estado informado")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="created_foreign_tender_updates",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Novedad de licitacion exterior"
        verbose_name_plural = "Novedades de licitaciones exteriores"
        ordering = ["-event_date", "-created_at"]

    def __str__(self):
        return f"{self.event_date} - {self.process.process_number}"

    def save(self, *args, **kwargs):
        if self.organization:
            self.organization = self.organization.upper().strip()
        if self.document_number:
            self.document_number = self.document_number.upper().strip()
        super().save(*args, **kwargs)


class TenderStage(models.Model):
    STATUS_CHOICES = [
        ("PENDIENTE", "Pendiente"),
        ("EN_CURSO", "En curso"),
        ("COMPLETADA", "Completada"),
        ("OMITIDA", "Omitida"),
    ]

    tender = models.ForeignKey(
        TenderProcess,
        on_delete=models.CASCADE,
        related_name="stages",
        verbose_name="Licitacion",
    )
    stage_number = models.PositiveIntegerField(verbose_name="Numero de etapa")
    name = models.CharField(max_length=150, verbose_name="Nombre de etapa")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDIENTE", verbose_name="Estado")
    estimated_date = models.DateField(blank=True, null=True, verbose_name="Fecha estimada")
    start_date = models.DateField(blank=True, null=True, verbose_name="Fecha de inicio real")
    end_date = models.DateField(blank=True, null=True, verbose_name="Fecha de fin real")
    responsible = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="managed_tender_stages",
        verbose_name="Usuario responsable",
    )
    notes = models.TextField(blank=True, verbose_name="Observaciones")

    class Meta:
        verbose_name = "Etapa de licitacion"
        verbose_name_plural = "Etapas de licitacion"
        ordering = ["stage_number"]
        unique_together = ("tender", "stage_number")

    def __str__(self):
        return f"Etapa {self.stage_number}: {self.name} - {self.tender.process_number}"


@receiver(post_save, sender=TenderProcess)
def create_tender_stages(sender, instance, created, **kwargs):
    if created:
        default_stages = [
            "Solicitud de Contratacion",
            "Afectacion Preventiva",
            "Elaboracion de Pliego",
            "Aprobacion de Pliego",
            "Llamado y Publicacion",
            "Consultas y Circulares",
            "Acto de Apertura",
            "Analisis de Ofertas",
            "Dictamen de Evaluacion",
            "Impugnaciones",
            "Adjudicacion",
            "Notificacion a Oferentes",
            "Firma de Contrato / Orden de Compra",
        ]
        stages_to_create = [
            TenderStage(
                tender=instance,
                stage_number=idx,
                name=name,
                status="PENDIENTE"
            )
            for idx, name in enumerate(default_stages, start=1)
        ]
        TenderStage.objects.bulk_create(stages_to_create)

class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    message = models.CharField(max_length=255)
    link = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Notification for {self.user.username}: {self.message}"

# reload

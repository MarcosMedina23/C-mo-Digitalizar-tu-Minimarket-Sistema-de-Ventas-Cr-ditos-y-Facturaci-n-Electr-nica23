# shared/mixins.py
from django.contrib import messages
from django.shortcuts import redirect
from django.core.exceptions import PermissionDenied
from django.db.models import Sum, Count, Avg, F
from django.http import HttpResponse
from django.template.loader import render_to_string
from io import BytesIO
from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill


class StaffRequiredMixin:
    """
    Mixin que verifica si el usuario es miembro del staff.
    Si no es staff, redirige con mensaje de error.
    """
    staff_redirect_url = '/'
    staff_error_message = 'No tienes permiso para realizar esta acción. Se requiere acceso de staff.'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.error(request, 'Debes iniciar sesión primero.')
            return redirect('login')
        
        if not request.user.is_staff:
            messages.error(request, self.staff_error_message)
            return redirect(self.staff_redirect_url)
        
        return super().dispatch(request, *args, **kwargs)


# ============================================================
# MIXIN PARA ROLES CON VALIDACIÓN EXTRA
# ============================================================
class GroupRequiredMixin:
    """
    Mixin que verifica si el usuario pertenece a alguno
    de los roles (grupos) indicados en group_required.
    CON VALIDACIONES EXTRAS para asegurar que SOLO los roles
    permitidos puedan acceder.
    """
    group_required = []  # Lista de roles permitidos
    group_redirect_url = '/'  # A dónde redirigir si no tiene el rol
    group_error_message = 'No tienes permiso para acceder a esta sección.'

    def dispatch(self, request, *args, **kwargs):
        # 1. Verificar autenticación
        if not request.user.is_authenticated:
            messages.error(request, 'Debes iniciar sesión primero.')
            return redirect('login')
        
        # 2. El superusuario siempre pasa
        if request.user.is_superuser:
            return super().dispatch(request, *args, **kwargs)
        
        # 3. Verificar que group_required no esté vacío
        if not self.group_required:
            # Si no se definieron roles, solo superusuario puede acceder
            messages.error(request, 'Esta sección requiere permisos especiales.')
            return redirect(self.group_redirect_url)
        
        # 4. Obtener los roles del usuario
        user_groups = list(request.user.groups.values_list('name', flat=True))
        
        # 5. Verificar si el usuario tiene ALGUNO de los roles requeridos
        has_required_role = any(role in user_groups for role in self.group_required)
        
        if not has_required_role:
            messages.error(request, f'{self.group_error_message} Se requiere uno de estos roles: {", ".join(self.group_required)}')
            return redirect(self.group_redirect_url)
        
        # 6. Validación extra: si el rol es Vendedor, verificar permisos específicos
        if 'Vendedor' in user_groups and 'Administrador' not in user_groups:
            # Vendedor solo puede acceder a vistas de Clientes y Facturas
            allowed_paths = ['customer', 'invoice']
            current_path = request.path
            if not any(path in current_path for path in allowed_paths):
                messages.error(request, 'Los vendedores solo pueden acceder a Clientes y Facturas.')
                return redirect(self.group_redirect_url)
        
        # 7. Validación extra: si el rol es Analista de Compras
        if 'Analista de Compras' in user_groups and 'Administrador' not in user_groups:
            # Analista solo puede acceder a vistas de catálogo y compras
            allowed_paths = ['brand', 'productgroup', 'supplier', 'product', 'purchase']
            current_path = request.path
            if not any(path in current_path for path in allowed_paths):
                messages.error(request, 'Los analistas de compras solo pueden acceder al catálogo y compras.')
                return redirect(self.group_redirect_url)
        
        return super().dispatch(request, *args, **kwargs)


# ============================================================
# MIXIN PARA VENDEDOR (SOLO CLIENTES Y FACTURAS)
# ============================================================
class VendedorRequiredMixin(GroupRequiredMixin):
    """Mixin específico para Vendedor."""
    group_required = ['Vendedor', 'Administrador']
    group_redirect_url = '/'
    group_error_message = 'Acceso denegado. Esta sección es solo para Vendedores y Administradores.'


# ============================================================
# MIXIN PARA ANALISTA DE COMPRAS (SOLO CATÁLOGO Y COMPRAS)
# ============================================================
class AnalistaRequiredMixin(GroupRequiredMixin):
    """Mixin específico para Analista de Compras."""
    group_required = ['Analista de Compras', 'Administrador']
    group_redirect_url = '/'
    group_error_message = 'Acceso denegado. Esta sección es solo para Analistas de Compras y Administradores.'


# ============================================================
# MIXIN DE EXPORTACIÓN
# ============================================================
class ExportMixin:
    """
    Mixin para exportar listados a PDF y Excel.
    """
    export_fields = []
    export_filename = 'export'
    export_title = 'Export'

    def export_to_pdf(self):
        data = self.get_export_data()
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(letter))
        elements = []
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            'Title',
            parent=styles['Heading1'],
            fontSize=16,
            alignment=1,
            spaceAfter=20
        )
        elements.append(Paragraph(self.export_title, title_style))

        table_data = []
        headers = [label for field, label in self.export_fields]
        table_data.append(headers)
        table_data.extend(data)

        table = Table(table_data)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2563EB')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))

        elements.append(table)
        doc.build(elements)
        buffer.seek(0)

        response = HttpResponse(buffer.read(), content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{self.export_filename}.pdf"'
        return response

    def export_to_excel(self):
        data = self.get_export_data()
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = self.export_title

        headers = [label for field, label in self.export_fields]
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill(start_color='2563EB', end_color='2563EB', fill_type='solid')
            cell.alignment = Alignment(horizontal='center')

        for row_idx, row_data in enumerate(data, 2):
            for col_idx, value in enumerate(row_data, 1):
                ws.cell(row=row_idx, column=col_idx, value=value)

        for col in ws.columns:
            max_length = 0
            column = col[0].column_letter
            for cell in col:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 30)
            ws.column_dimensions[column].width = adjusted_width

        buffer = BytesIO()
        wb.save(buffer)
        buffer.seek(0)

        response = HttpResponse(buffer.read(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = f'attachment; filename="{self.export_filename}.xlsx"'
        return response
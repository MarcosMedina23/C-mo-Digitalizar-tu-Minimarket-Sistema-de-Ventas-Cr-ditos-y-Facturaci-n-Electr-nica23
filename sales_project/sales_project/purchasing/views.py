# purchasing/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.db.models import F, Avg, Sum, Count
from django.core.exceptions import PermissionDenied

from decimal import Decimal
from io import BytesIO
from datetime import datetime
import html as html_module

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

from .models import Purchase, PurchaseDetail
from .forms import PurchaseForm, PurchaseDetailFormSet
from billing.models import Product, Supplier
from shared.mixins import AnalistaRequiredMixin
from shared.decorators import audit_action


@login_required
def purchase_list(request):
    # Verificar permisos manualmente
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Analista de Compras' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para ver compras.')
            return redirect('billing:home')
    
    purchases = Purchase.objects.select_related('supplier').all()

    supplier_id = request.GET.get('supplier', '')
    if supplier_id:
        purchases = purchases.filter(supplier_id=supplier_id)

    date_from = request.GET.get('date_from', '')
    date_to   = request.GET.get('date_to', '')
    if date_from and date_to:
        purchases = purchases.filter(purchase_date__date__range=[date_from, date_to])
    elif date_from:
        purchases = purchases.filter(purchase_date__date__gte=date_from)
    elif date_to:
        purchases = purchases.filter(purchase_date__date__lte=date_to)

    year = request.GET.get('year', '')
    if year:
        purchases = purchases.filter(purchase_date__year=year)

    suppliers = Supplier.objects.filter(is_active=True).order_by('name')

    return render(request, 'purchasing/purchase_list.html', {
        'purchases': purchases,
        'suppliers': suppliers,
        'supplier_id': supplier_id,
        'date_from': date_from,
        'date_to': date_to,
        'year': year,
    })


@login_required
def purchase_create(request):
    # Verificar permisos manualmente
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Analista de Compras' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para crear compras.')
            return redirect('billing:home')
    
    if request.method == 'POST':
        form = PurchaseForm(request.POST)
        formset = PurchaseDetailFormSet(request.POST)
        if form.is_valid() and formset.is_valid():
            purchase = form.save(commit=False)
            purchase.save()
            formset.instance = purchase
            formset.save()

            subtotal = sum(d.subtotal for d in purchase.details.all())
            purchase.subtotal = subtotal
            purchase.tax = subtotal * Decimal('0.15')
            purchase.total = purchase.subtotal + purchase.tax
            purchase.save()

            for detail in purchase.details.all():
                Product.objects.filter(pk=detail.product.pk).update(
                    stock=F('stock') + detail.quantity
                )

            messages.success(request, f'Compra #{purchase.id} registrada. Total: ${purchase.total}')
            return redirect('purchasing:purchase_list')
    else:
        form = PurchaseForm()
        formset = PurchaseDetailFormSet()

    import json
    products_prices = json.dumps(
        {str(p.id): str(p.unit_price) for p in Product.objects.filter(is_active=True)}
    )
    return render(request, 'purchasing/purchase_form.html', {
        'form': form,
        'formset': formset,
        'title': 'Nueva Compra',
        'products_prices': products_prices,
    })


@login_required
def purchase_detail(request, pk):
    # Verificar permisos manualmente
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Analista de Compras' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para ver detalles de compras.')
            return redirect('billing:home')
    
    purchase = get_object_or_404(
        Purchase.objects.select_related('supplier').prefetch_related('details__product'),
        pk=pk
    )
    return render(request, 'purchasing/purchase_detail.html', {'purchase': purchase})


@login_required
def purchase_delete(request, pk):
    # Verificar permisos manualmente
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Analista de Compras' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para eliminar compras.')
            return redirect('billing:home')
    
    purchase = get_object_or_404(
        Purchase.objects.prefetch_related('details__product'),
        pk=pk,
    )
    if request.method == 'POST':
        for detail in purchase.details.all():
            Product.objects.filter(pk=detail.product.pk).update(
                stock=F('stock') - detail.quantity
            )
        purchase_id = purchase.id
        purchase.delete()
        messages.success(request, f'Compra #{purchase_id} eliminada y stock revertido.')
        return redirect('purchasing:purchase_list')
    return render(request, 'purchasing/purchase_confirm_delete.html', {'object': purchase})


@login_required
def purchase_pdf(request, pk):
    # Verificar permisos manualmente
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Analista de Compras' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para generar PDF de compras.')
            return redirect('billing:home')
    
    purchase = get_object_or_404(
        Purchase.objects.select_related('supplier').prefetch_related('details__product'),
        pk=pk,
    )

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=letter,
        rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40,
    )
    elements = []
    styles = getSampleStyleSheet()
    esc = html_module.escape
    available_width = letter[0] - 80

    title_style = ParagraphStyle(
        'PurchTitle', parent=styles['Heading1'],
        fontSize=22, textColor=colors.HexColor('#0C1427'),
        alignment=1, spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        'PurchSub', parent=styles['Normal'],
        fontSize=11, textColor=colors.HexColor('#6B7280'),
        alignment=1, spaceAfter=16,
    )
    label_style = ParagraphStyle('PurchLabel', parent=styles['Normal'],
                                 fontSize=10, fontName='Helvetica-Bold')
    value_style = ParagraphStyle('PurchValue', parent=styles['Normal'], fontSize=10)
    hdr_style   = ParagraphStyle('TblHdr', parent=styles['Normal'],
                                 fontSize=10, fontName='Helvetica-Bold',
                                 textColor=colors.whitesmoke)
    cell_style  = ParagraphStyle('TblCell', parent=styles['Normal'], fontSize=10, leading=14)
    cell_r      = ParagraphStyle('TblCellR', parent=styles['Normal'], fontSize=10,
                                 leading=14, alignment=2)
    tot_lbl     = ParagraphStyle('TotLbl', parent=styles['Normal'],
                                 fontSize=10, fontName='Helvetica-Bold', alignment=2)
    tot_val     = ParagraphStyle('TotVal', parent=styles['Normal'], fontSize=10, alignment=2)
    grand_lbl   = ParagraphStyle('GrandLbl', parent=styles['Normal'],
                                 fontSize=12, fontName='Helvetica-Bold', alignment=2)
    grand_val   = ParagraphStyle('GrandVal', parent=styles['Normal'],
                                 fontSize=12, fontName='Helvetica-Bold', alignment=2,
                                 textColor=colors.HexColor('#2563EB'))

    elements.append(Paragraph('ORDEN DE COMPRA', title_style))
    elements.append(Paragraph('Minimarket Murcielago S.A.', sub_style))

    def lp(t): return Paragraph(esc(t), label_style)
    def vp(t): return Paragraph(esc(str(t)), value_style)

    cw = available_width / 4
    info_rows = [
        [lp('Compra #:'),   vp(purchase.id),
         lp('Fecha:'),      vp(purchase.purchase_date.strftime('%d/%m/%Y %H:%M'))],
        [lp('Proveedor:'),  vp(purchase.supplier.name),
         lp('N° Factura:'), vp(purchase.document_number)],
    ]
    if purchase.supplier.email:
        info_rows.append([lp('Email:'), vp(purchase.supplier.email), vp(''), vp('')])
    if purchase.supplier.phone:
        info_rows.append([lp('Teléfono:'), vp(purchase.supplier.phone), vp(''), vp('')])

    info_table = Table(info_rows, colWidths=[cw * 0.8, cw * 1.4, cw * 0.8, cw * 1.0])
    info_table.setStyle(TableStyle([
        ('VALIGN',        (0, 0), (-1, -1), 'TOP'),
        ('BACKGROUND',    (0, 0), (-1, -1), colors.HexColor('#F3F4F6')),
        ('BOX',           (0, 0), (-1, -1), 0.5, colors.HexColor('#E5E7EB')),
        ('INNERGRID',     (0, 0), (-1, -1), 0.25, colors.HexColor('#E5E7EB')),
        ('LEFTPADDING',   (0, 0), (-1, -1), 8),
        ('RIGHTPADDING',  (0, 0), (-1, -1), 8),
        ('TOPPADDING',    (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(info_table)
    elements.append(Spacer(1, 0.3 * inch))

    col_w = [available_width * p for p in (0.45, 0.15, 0.20, 0.20)]
    detail_rows = [[
        Paragraph('Producto',     hdr_style),
        Paragraph('Cantidad',     hdr_style),
        Paragraph('Costo Unit.',  hdr_style),
        Paragraph('Subtotal',     hdr_style),
    ]]
    for d in purchase.details.all():
        detail_rows.append([
            Paragraph(esc(d.product.name), cell_style),
            Paragraph(str(d.quantity),     cell_r),
            Paragraph(f'${d.unit_cost}',   cell_r),
            Paragraph(f'${d.subtotal}',    cell_r),
        ])

    num_data_rows = len(detail_rows)
    detail_rows.append(['', '', Paragraph('Subtotal:',   tot_lbl), Paragraph(f'${purchase.subtotal}', tot_val)])
    detail_rows.append(['', '', Paragraph('IVA (15%):', tot_lbl), Paragraph(f'${purchase.tax}',      tot_val)])
    detail_rows.append(['', '', Paragraph('TOTAL:',      grand_lbl), Paragraph(f'${purchase.total}', grand_val)])

    det_table = Table(detail_rows, colWidths=col_w, repeatRows=1)
    det_table.setStyle(TableStyle([
        ('BACKGROUND',    (0, 0),              (-1, 0),                   colors.HexColor('#0C1427')),
        ('LINEBELOW',     (0, 0),              (-1, 0),                   2, colors.HexColor('#2563EB')),
        ('ROWBACKGROUNDS',(0, 1),              (-1, num_data_rows - 1),   [colors.white, colors.HexColor('#F3F4F6')]),
        ('GRID',          (0, 0),              (-1, num_data_rows - 1),   0.5, colors.HexColor('#E5E7EB')),
        ('LINEABOVE',     (2, num_data_rows),  (3, num_data_rows),        1, colors.HexColor('#2563EB')),
        ('BACKGROUND',    (2, num_data_rows + 2), (3, num_data_rows + 2), colors.HexColor('#DBEAFE')),
        ('BOX',           (2, num_data_rows + 2), (3, num_data_rows + 2), 1.5, colors.HexColor('#2563EB')),
        ('VALIGN',        (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING',   (0, 0), (-1, -1), 8),
        ('RIGHTPADDING',  (0, 0), (-1, -1), 8),
        ('TOPPADDING',    (0, 0), (-1, -1), 7),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
    ]))
    elements.append(det_table)

    elements.append(Spacer(1, 0.4 * inch))
    foot_style = ParagraphStyle('Foot', parent=styles['Normal'],
                                fontSize=8, textColor=colors.HexColor('#6B7280'), alignment=1)
    elements.append(Paragraph(
        f'Documento generado el {datetime.now().strftime("%d/%m/%Y a las %H:%M")}',
        foot_style,
    ))

    doc.build(elements)
    buffer.seek(0)
    response = HttpResponse(buffer.read(), content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="compra_{purchase.id}.pdf"'
    return response


@login_required
def purchase_report(request):
    # Verificar permisos manualmente
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Analista de Compras' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para ver el reporte de compras.')
            return redirect('billing:home')
    
    report = (
        PurchaseDetail.objects
        .values('product__id', 'product__name', 'product__brand__name')
        .annotate(
            avg_cost=Avg('unit_cost'),
            total_quantity=Sum('quantity'),
            total_spent=Sum('subtotal'),
            purchase_count=Count('purchase', distinct=True),
        )
        .order_by('product__name')
    )

    totals = PurchaseDetail.objects.aggregate(
        grand_avg=Avg('unit_cost'),
        grand_total=Sum('subtotal'),
        grand_qty=Sum('quantity'),
    )

    return render(request, 'purchasing/purchase_report.html', {
        'report': report,
        'totals': totals,
    })
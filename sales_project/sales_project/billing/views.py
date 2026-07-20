# billing/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.utils.decorators import method_decorator
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from django.urls import reverse_lazy
from django.contrib.auth import login
from django.http import HttpResponse
from decimal import Decimal
from django.db.models import Q, Sum, F, Avg
from django.utils import timezone
from datetime import timedelta, datetime
from io import BytesIO
import json
import html as html_module

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

from .models import *
from .forms import SignUpForm, BrandForm, InvoiceForm, InvoiceDetailFormSet
from .ProductForm import ProductForm
from shared.mixins import StaffRequiredMixin, ExportMixin, VendedorRequiredMixin, AnalistaRequiredMixin, GroupRequiredMixin
from shared.decorators import audit_action


# === HOME ===
@login_required
def home(request):
    """Vista principal del sistema. Muestra resumen general."""
    from purchasing.models import Purchase, PurchaseDetail

    low_stock_qs = Product.objects.filter(stock__lte=5, is_active=True)
    low_stock_count = low_stock_qs.count()
    top_products = (
        Product.objects
        .annotate(total_sold=Sum('invoice_details__quantity'))
        .filter(total_sold__isnull=False)
        .order_by('-total_sold')[:3]
    )

    DAYS_ES = ['LUN', 'MAR', 'MIÉ', 'JUE', 'VIE', 'SÁB', 'DOM']
    today = timezone.now().date()
    week_start = today - timedelta(days=today.weekday())
    week_data = []
    for i in range(7):
        day = week_start + timedelta(days=i)
        total = float(Invoice.objects.filter(
            invoice_date__date=day
        ).aggregate(t=Sum('total'))['t'] or 0)
        week_data.append({'day': DAYS_ES[i], 'total': total, 'is_today': day == today})
    max_val = max((d['total'] for d in week_data), default=0)
    for d in week_data:
        d['height'] = max(10, int(d['total'] / max_val * 80)) if max_val > 0 else 16
        d['is_max'] = max_val > 0 and d['total'] == max_val

    purchase_report = (
        PurchaseDetail.objects
        .values('product__name', 'product__brand__name')
        .annotate(
            avg_cost=Avg('unit_cost'),
            total_spent=Sum('subtotal'),
            total_qty=Sum('quantity'),
        )
        .order_by('-total_spent')[:5]
    )
    total_purchases = Purchase.objects.aggregate(s=Sum('total'))['s'] or 0
    total_purchase_count = Purchase.objects.count()

    active_customers = Customer.objects.filter(is_active=True).count()
    total_customers  = Customer.objects.count()
    active_invoices  = Invoice.objects.filter(is_active=True)
    total_invoices   = active_invoices.count()
    total_sales      = active_invoices.aggregate(s=Sum('total'))['s'] or 0

    context = {
        'total_brands': Brand.objects.count(),
        'total_products': Product.objects.filter(is_active=True).count(),
        'total_customers': total_customers,
        'active_customers': active_customers,
        'total_invoices': total_invoices,
        'recent_invoices': active_invoices[:5],
        'low_stock': low_stock_qs,
        'total_sales': total_sales,
        'low_stock_count': low_stock_count,
        'top_products': top_products,
        'week_data': week_data,
        'purchase_report': purchase_report,
        'total_purchases': total_purchases,
        'total_purchase_count': total_purchase_count,
    }
    return render(request, 'billing/home.html', context)


# === REGISTRO ===
class SignUpView(CreateView):
    form_class = SignUpForm
    template_name = 'registration/signup.html'
    success_url = reverse_lazy('billing:brand_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)
        return response


# ============================================================
# BRAND - SOLO ANALISTA DE COMPRAS Y ADMINISTRADOR
# ============================================================
@login_required
@audit_action('LIST_BRANDS')
def brand_list(request):
    # Verificar permisos manualmente también en FBV
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Analista de Compras' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para ver marcas.')
            return redirect('billing:home')
    
    brands = Brand.objects.all()
    return render(request, 'billing/brand_list.html', {'brands': brands})


@login_required
@audit_action('CREATE_BRAND')
def brand_create(request):
    # Verificar permisos manualmente también en FBV
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Analista de Compras' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para crear marcas.')
            return redirect('billing:home')
    
    if request.method == 'POST':
        form = BrandForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, '¡Marca creada!')
            return redirect('billing:brand_list')
    else:
        form = BrandForm()
    return render(request, 'billing/brand_form.html', {'form': form, 'title': 'Crear Marca'})


@login_required
@audit_action('UPDATE_BRAND')
def brand_update(request, pk):
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Analista de Compras' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para editar marcas.')
            return redirect('billing:home')
    
    brand = get_object_or_404(Brand, pk=pk)
    if request.method == 'POST':
        form = BrandForm(request.POST, instance=brand)
        if form.is_valid():
            form.save()
            messages.success(request, '¡Marca actualizada!')
            return redirect('billing:brand_list')
    else:
        form = BrandForm(instance=brand)
    return render(request, 'billing/brand_form.html', {'form': form, 'title': 'Editar Marca'})


@login_required
@audit_action('DELETE_BRAND')
def brand_delete(request, pk):
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Analista de Compras' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para eliminar marcas.')
            return redirect('billing:home')
    
    brand = get_object_or_404(Brand, pk=pk)
    if request.method == 'POST':
        if brand.can_delete():
            brand.delete()
            messages.success(request, '¡Marca eliminada correctamente!')
        else:
            brand.is_active = False
            brand.save()
            messages.warning(request, 'La marca tiene productos asociados. Se ha desactivado en lugar de eliminar.')
        return redirect('billing:brand_list')
    
    has_products = brand.products.exists()
    return render(request, 'billing/brand_confirm_delete.html', {
        'object': brand,
        'has_related': has_products,
        'related_products': brand.products.all() if has_products else [],
    })


# ============================================================
# PRODUCTGROUP - SOLO ANALISTA DE COMPRAS Y ADMINISTRADOR
# ============================================================
@method_decorator(audit_action('LIST_PRODUCT_GROUPS'), name='dispatch')
class ProductGroupListView(LoginRequiredMixin, AnalistaRequiredMixin, ListView):
    model = ProductGroup
    template_name = 'billing/productgroup_list.html'
    context_object_name = 'items'


@method_decorator(audit_action('CREATE_PRODUCT_GROUP'), name='dispatch')
class ProductGroupCreateView(LoginRequiredMixin, AnalistaRequiredMixin, CreateView):
    model = ProductGroup
    fields = ['name', 'is_active']
    template_name = 'billing/productgroup_form.html'
    success_url = reverse_lazy('billing:productgroup_list')


@method_decorator(audit_action('UPDATE_PRODUCT_GROUP'), name='dispatch')
class ProductGroupUpdateView(LoginRequiredMixin, AnalistaRequiredMixin, UpdateView):
    model = ProductGroup
    fields = ['name', 'is_active']
    template_name = 'billing/productgroup_form.html'
    success_url = reverse_lazy('billing:productgroup_list')


@method_decorator(audit_action('DELETE_PRODUCT_GROUP'), name='dispatch')
class ProductGroupDeleteView(LoginRequiredMixin, AnalistaRequiredMixin, StaffRequiredMixin, DeleteView):
    model = ProductGroup
    template_name = 'billing/productgroup_confirm_delete.html'
    success_url = reverse_lazy('billing:productgroup_list')
    staff_redirect_url = '/groups/'
    
    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        if self.object.can_delete():
            self.object.delete()
            messages.success(request, '¡Grupo eliminado correctamente!')
        else:
            self.object.is_active = False
            self.object.save()
            messages.warning(request, 'El grupo tiene productos asociados. Se ha desactivado en lugar de eliminar.')
        return redirect(self.get_success_url())
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['has_related'] = self.object.products.exists()
        context['related_products'] = self.object.products.all() if self.object.products.exists() else []
        return context


# ============================================================
# SUPPLIER - SOLO ANALISTA DE COMPRAS Y ADMINISTRADOR
# ============================================================
@method_decorator(audit_action('LIST_SUPPLIERS'), name='dispatch')
class SupplierListView(LoginRequiredMixin, AnalistaRequiredMixin, ListView):
    model = Supplier
    template_name = 'billing/supplier_list.html'
    context_object_name = 'items'


@method_decorator(audit_action('CREATE_SUPPLIER'), name='dispatch')
class SupplierCreateView(LoginRequiredMixin, AnalistaRequiredMixin, CreateView):
    model = Supplier
    fields = ['name', 'contact_name', 'email', 'phone', 'address', 'is_active']
    template_name = 'billing/supplier_form.html'
    success_url = reverse_lazy('billing:supplier_list')


@method_decorator(audit_action('UPDATE_SUPPLIER'), name='dispatch')
class SupplierUpdateView(LoginRequiredMixin, AnalistaRequiredMixin, UpdateView):
    model = Supplier
    fields = ['name', 'contact_name', 'email', 'phone', 'address', 'is_active']
    template_name = 'billing/supplier_form.html'
    success_url = reverse_lazy('billing:supplier_list')


@method_decorator(audit_action('DELETE_SUPPLIER'), name='dispatch')
class SupplierDeleteView(LoginRequiredMixin, AnalistaRequiredMixin, StaffRequiredMixin, DeleteView):
    model = Supplier
    template_name = 'billing/supplier_confirm_delete.html'
    success_url = reverse_lazy('billing:supplier_list')
    staff_redirect_url = '/suppliers/'


# ============================================================
# PRODUCT - ANALISTA PUEDE CRUD, VENDEDOR SOLO VER
# ============================================================
@method_decorator(audit_action('LIST_PRODUCTS'), name='dispatch')
class ProductListView(LoginRequiredMixin, GroupRequiredMixin, ExportMixin, ListView):
    model = Product
    template_name = 'billing/product_list.html'
    context_object_name = 'items'
    paginate_by = 10
    group_required = ['Analista de Compras', 'Vendedor', 'Administrador']
    group_redirect_url = '/'
    group_error_message = 'No tienes permiso para ver productos.'
    
    export_fields = [
        ('name', 'Nombre'),
        ('description', 'Descripción'),
        ('brand.name', 'Marca'),
        ('group.name', 'Grupo'),
        ('unit_price', 'Precio Unitario'),
        ('stock', 'Stock'),
        ('is_active', 'Activo'),
    ]
    export_filename = 'productos'
    export_title = 'Lista de Productos'
    
    _export_field_map = {
        'name':        ('name',        'Nombre'),
        'description': ('description', 'Descripción'),
        'brand':       ('brand.name',  'Marca'),
        'group':       ('group.name',  'Grupo'),
        'unit_price':  ('unit_price',  'Precio Unitario'),
        'stock':       ('stock',       'Stock'),
        'is_active':   ('is_active',   'Activo'),
    }

    def get(self, request, *args, **kwargs):
        export_format = request.GET.get('export')
        if export_format in ('pdf', 'excel'):
            # Verificar que el usuario pueda exportar
            if not request.user.is_superuser:
                user_groups = list(request.user.groups.values_list('name', flat=True))
                if 'Analista de Compras' not in user_groups and 'Administrador' not in user_groups:
                    messages.error(request, 'No tienes permiso para exportar productos.')
                    return redirect('billing:product_list')
            
            cols_param = request.GET.get('cols', '')
            if cols_param:
                selected_keys = [k.strip() for k in cols_param.split(',') if k.strip() in self._export_field_map]
                if selected_keys:
                    self.export_fields = [self._export_field_map[k] for k in selected_keys]
            if export_format == 'pdf':
                return self.export_to_pdf()
            return self.export_to_excel()
        return super().get(request, *args, **kwargs)
    
    def get_queryset(self):
        queryset = Product.objects.all()
        
        name = self.request.GET.get('name', '')
        if name:
            queryset = queryset.filter(name__icontains=name)
        
        description = self.request.GET.get('description', '')
        if description:
            queryset = queryset.filter(description__icontains=description)
        
        brand = self.request.GET.get('brand', '')
        if brand:
            queryset = queryset.filter(brand_id=brand)
        
        group = self.request.GET.get('group', '')
        if group:
            queryset = queryset.filter(group_id=group)
        
        supplier = self.request.GET.get('supplier', '')
        if supplier:
            queryset = queryset.filter(suppliers__id=supplier)
        
        min_price = self.request.GET.get('min_price', '')
        if min_price:
            try:
                queryset = queryset.filter(unit_price__gte=Decimal(min_price))
            except:
                pass
        
        max_price = self.request.GET.get('max_price', '')
        if max_price:
            try:
                queryset = queryset.filter(unit_price__lte=Decimal(max_price))
            except:
                pass
        
        min_stock = self.request.GET.get('min_stock', '')
        if min_stock:
            try:
                queryset = queryset.filter(stock__gte=int(min_stock))
            except:
                pass
        
        max_stock = self.request.GET.get('max_stock', '')
        if max_stock:
            try:
                queryset = queryset.filter(stock__lte=int(max_stock))
            except:
                pass
        
        is_active = self.request.GET.get('is_active', '')
        if is_active == 'true':
            queryset = queryset.filter(is_active=True)
        elif is_active == 'false':
            queryset = queryset.filter(is_active=False)
        
        return queryset.distinct()
    
    def get_export_data(self):
        queryset = self.get_queryset()
        data = []
        for obj in queryset:
            row = []
            for field_name, label in self.export_fields:
                try:
                    if '.' in field_name:
                        parts = field_name.split('.')
                        value = obj
                        for part in parts:
                            value = getattr(value, part)
                    else:
                        value = getattr(obj, field_name)
                    if isinstance(value, bool):
                        value = 'Sí' if value else 'No'
                    elif hasattr(value, '__str__'):
                        value = str(value)
                    row.append(value or '')
                except AttributeError:
                    row.append('')
            data.append(row)
        return data
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['brands'] = Brand.objects.all()
        context['groups'] = ProductGroup.objects.all()
        context['suppliers'] = Supplier.objects.all()
        context['name'] = self.request.GET.get('name', '')
        context['description'] = self.request.GET.get('description', '')
        context['brand'] = self.request.GET.get('brand', '')
        context['group'] = self.request.GET.get('group', '')
        context['supplier'] = self.request.GET.get('supplier', '')
        context['min_price'] = self.request.GET.get('min_price', '')
        context['max_price'] = self.request.GET.get('max_price', '')
        context['min_stock'] = self.request.GET.get('min_stock', '')
        context['max_stock'] = self.request.GET.get('max_stock', '')
        context['is_active'] = self.request.GET.get('is_active', '')
        context['export_field_choices'] = [
            ('name',        'Nombre'),
            ('description', 'Descripción'),
            ('brand',       'Marca'),
            ('group',       'Grupo'),
            ('unit_price',  'Precio Unitario'),
            ('stock',       'Stock'),
            ('is_active',   'Activo'),
        ]
        return context


@method_decorator(audit_action('CREATE_PRODUCT'), name='dispatch')
class ProductCreateView(LoginRequiredMixin, AnalistaRequiredMixin, CreateView):
    model = Product
    form_class = ProductForm
    template_name = 'billing/product_form.html'
    success_url = reverse_lazy('billing:product_list')


@method_decorator(audit_action('VIEW_PRODUCT'), name='dispatch')
class ProductDetailView(LoginRequiredMixin, GroupRequiredMixin, DetailView):
    model = Product
    template_name = 'billing/product_detail.html'
    context_object_name = 'product'
    group_required = ['Analista de Compras', 'Vendedor', 'Administrador']
    group_redirect_url = '/'
    group_error_message = 'No tienes permiso para ver detalles del producto.'


@method_decorator(audit_action('UPDATE_PRODUCT'), name='dispatch')
class ProductUpdateView(LoginRequiredMixin, AnalistaRequiredMixin, UpdateView):
    model = Product
    form_class = ProductForm
    template_name = 'billing/product_form.html'
    success_url = reverse_lazy('billing:product_list')


@method_decorator(audit_action('DELETE_PRODUCT'), name='dispatch')
class ProductDeleteView(LoginRequiredMixin, AnalistaRequiredMixin, StaffRequiredMixin, DeleteView):
    model = Product
    template_name = 'billing/product_confirm_delete.html'
    success_url = reverse_lazy('billing:product_list')
    staff_redirect_url = '/products/'


# ============================================================
# CUSTOMER - SOLO VENDEDOR Y ADMINISTRADOR
# ============================================================
@method_decorator(audit_action('LIST_CUSTOMERS'), name='dispatch')
class CustomerListView(LoginRequiredMixin, VendedorRequiredMixin, ListView):
    model = Customer
    template_name = 'billing/customer_list.html'
    context_object_name = 'items'


@method_decorator(audit_action('CREATE_CUSTOMER'), name='dispatch')
class CustomerCreateView(LoginRequiredMixin, VendedorRequiredMixin, CreateView):
    model = Customer
    fields = ['dni', 'first_name', 'last_name', 'email', 'phone', 'address', 'is_active']
    template_name = 'billing/customer_form.html'
    success_url = reverse_lazy('billing:customer_list')


@method_decorator(audit_action('UPDATE_CUSTOMER'), name='dispatch')
class CustomerUpdateView(LoginRequiredMixin, VendedorRequiredMixin, UpdateView):
    model = Customer
    fields = ['dni', 'first_name', 'last_name', 'email', 'phone', 'address', 'is_active']
    template_name = 'billing/customer_form.html'
    success_url = reverse_lazy('billing:customer_list')


@method_decorator(audit_action('DELETE_CUSTOMER'), name='dispatch')
class CustomerDeleteView(LoginRequiredMixin, VendedorRequiredMixin, StaffRequiredMixin, DeleteView):
    model = Customer
    template_name = 'billing/customer_confirm_delete.html'
    success_url = reverse_lazy('billing:customer_list')
    
    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        if self.object.can_delete():
            self.object.delete()
            messages.success(request, '¡Cliente eliminado correctamente!')
        else:
            self.object.is_active = False
            self.object.save()
            messages.warning(request, 'El cliente tiene facturas asociadas. Se ha desactivado en lugar de eliminar.')
        return redirect(self.get_success_url())
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['has_related'] = self.object.invoices.exists()
        context['related_invoices'] = self.object.invoices.all() if self.object.invoices.exists() else []
        return context


# ============================================================
# INVOICE - SOLO VENDEDOR Y ADMINISTRADOR
# ============================================================
@login_required
def invoice_list(request):
    # Verificar permisos manualmente
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Vendedor' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para ver facturas.')
            return redirect('billing:home')
    
    invoices = Invoice.objects.select_related('customer').all()
    return render(request, 'billing/invoice_list.html', {'items': invoices})


@login_required
def invoice_create(request):
    # Verificar permisos manualmente
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Vendedor' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para crear facturas.')
            return redirect('billing:home')
    
    if request.method == 'POST':
        form = InvoiceForm(request.POST)
        formset = InvoiceDetailFormSet(request.POST)
        if form.is_valid() and formset.is_valid():
            invoice = form.save(commit=False)
            invoice.save()
            formset.instance = invoice
            formset.save()
            subtotal = sum(d.subtotal for d in invoice.details.all())
            invoice.subtotal = subtotal
            invoice.tax = subtotal * Decimal('0.15')
            invoice.total = invoice.subtotal + invoice.tax
            invoice.save()
            for detail in invoice.details.all():
                Product.objects.filter(pk=detail.product.pk).update(
                    stock=F('stock') - detail.quantity
                )
            messages.success(request, f'Factura #{invoice.id} creada. Total: ${invoice.total}')
            return redirect('billing:invoice_list')
    else:
        form = InvoiceForm()
        formset = InvoiceDetailFormSet()
    products_prices = json.dumps(
        {str(p.id): str(p.unit_price) for p in Product.objects.filter(is_active=True)}
    )
    return render(request, 'billing/invoice_form.html', {
        'form': form,
        'formset': formset,
        'title': 'Crear Factura',
        'products_prices': products_prices,
    })


@login_required
def invoice_detail(request, pk):
    # Verificar permisos manualmente
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Vendedor' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para ver facturas.')
            return redirect('billing:home')
    
    invoice = get_object_or_404(
        Invoice.objects.select_related('customer').prefetch_related('details__product'),
        pk=pk
    )
    return render(request, 'billing/invoice_detail.html', {'invoice': invoice})


# ============================================================
# INVOICE DELETE - CORREGIDO ✅ (NO MUESTRA ERROR FEO)
# ============================================================
@login_required
def invoice_delete(request, pk):
    # Verificar permisos manualmente
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Vendedor' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para eliminar facturas.')
            return redirect('billing:home')
    
    invoice = get_object_or_404(Invoice, pk=pk)
    
    # Verificar si tiene cuotas de ventas o compras
    from creditos_ventas.models import CuotaVenta
    from creditos_compras.models import CuotaCompra
    
    tiene_cuotas_ventas = CuotaVenta.objects.filter(factura_id=invoice.id).exists()
    tiene_cuotas_compras = CuotaCompra.objects.filter(compra_id=invoice.id).exists()
    tiene_cuotas = tiene_cuotas_ventas or tiene_cuotas_compras
    
    if request.method == 'POST':
        if tiene_cuotas:
            # Si tiene cuotas, solo desactivar en lugar de eliminar
            invoice.is_active = False
            invoice.save()
            messages.warning(
                request, 
                f'⚠️ La factura #{invoice.id} tiene cuotas asociadas. '
                'Se ha DESACTIVADO en lugar de eliminar.'
            )
            return redirect('billing:invoice_list')
        
        try:
            invoice_id = invoice.id
            invoice.delete()
            messages.success(request, f'✅ Factura #{invoice_id} eliminada correctamente.')
        except Exception as e:
            messages.error(request, f'❌ Error al eliminar la factura: {str(e)}')
        
        return redirect('billing:invoice_list')
    
    # Si tiene cuotas, mostrar mensaje de advertencia
    if tiene_cuotas:
        messages.warning(
            request, 
            f'⚠️ La factura #{invoice.id} tiene CUOTAS asociadas. '
            'No se puede eliminar. Se desactivará en su lugar.'
        )
    
    return render(request, 'billing/invoice_confirm_delete.html', {
        'object': invoice,
        'tiene_cuotas': tiene_cuotas,
        'tiene_cuotas_ventas': tiene_cuotas_ventas,
        'tiene_cuotas_compras': tiene_cuotas_compras,
    })


@login_required
def invoice_pdf(request, pk):
    # Verificar permisos manualmente
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Vendedor' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para generar PDF de facturas.')
            return redirect('billing:home')
    
    invoice = get_object_or_404(
        Invoice.objects.select_related('customer').prefetch_related('details__product'),
        pk=pk,
    )

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40,
    )

    elements = []
    styles = getSampleStyleSheet()
    esc = html_module.escape
    available_width = letter[0] - 80

    title_style = ParagraphStyle(
        'InvTitle', parent=styles['Heading1'],
        fontSize=22, textColor=colors.HexColor('#1f4788'),
        alignment=1, spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        'InvSub', parent=styles['Normal'],
        fontSize=11, textColor=colors.grey,
        alignment=1, spaceAfter=16,
    )
    label_style = ParagraphStyle(
        'InvLabel', parent=styles['Normal'],
        fontSize=10, fontName='Helvetica-Bold',
    )
    value_style = ParagraphStyle('InvValue', parent=styles['Normal'], fontSize=10)
    hdr_style = ParagraphStyle(
        'TblHdr', parent=styles['Normal'],
        fontSize=10, fontName='Helvetica-Bold',
        textColor=colors.whitesmoke,
    )
    cell_style = ParagraphStyle('TblCell', parent=styles['Normal'], fontSize=10, leading=14)
    cell_r = ParagraphStyle('TblCellR', parent=styles['Normal'], fontSize=10, leading=14, alignment=2)
    tot_lbl = ParagraphStyle('TotLbl', parent=styles['Normal'], fontSize=10, fontName='Helvetica-Bold', alignment=2)
    tot_val = ParagraphStyle('TotVal', parent=styles['Normal'], fontSize=10, alignment=2)
    grand_lbl = ParagraphStyle('GrandLbl', parent=styles['Normal'], fontSize=12, fontName='Helvetica-Bold', alignment=2)
    grand_val = ParagraphStyle('GrandVal', parent=styles['Normal'], fontSize=12, fontName='Helvetica-Bold', alignment=2)

    elements.append(Paragraph('FACTURA', title_style))
    elements.append(Paragraph('Minimarket Murciélago S.A.', sub_style))

    def lp(text): return Paragraph(esc(text), label_style)
    def vp(text): return Paragraph(esc(str(text)), value_style)

    cw = available_width / 4
    info_rows = [
        [lp('Factura #:'), vp(invoice.id),
         lp('Fecha:'),     vp(invoice.invoice_date.strftime('%d/%m/%Y %H:%M'))],
        [lp('Cliente:'),   vp(invoice.customer.full_name),
         lp('CI / RUC:'),  vp(invoice.customer.dni)],
    ]
    if invoice.customer.email:
        info_rows.append([lp('Email:'), vp(invoice.customer.email), vp(''), vp('')])
    if invoice.customer.phone:
        info_rows.append([lp('Teléfono:'), vp(invoice.customer.phone), vp(''), vp('')])

    info_table = Table(info_rows, colWidths=[cw * 0.8, cw * 1.4, cw * 0.8, cw * 1.0])
    info_table.setStyle(TableStyle([
        ('VALIGN',        (0, 0), (-1, -1), 'TOP'),
        ('BACKGROUND',    (0, 0), (-1, -1), colors.HexColor('#f8f9fa')),
        ('BOX',           (0, 0), (-1, -1), 0.5, colors.HexColor('#dee2e6')),
        ('INNERGRID',     (0, 0), (-1, -1), 0.25, colors.HexColor('#dee2e6')),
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
        Paragraph('Precio Unit.', hdr_style),
        Paragraph('Subtotal',     hdr_style),
    ]]
    for detail in invoice.details.all():
        detail_rows.append([
            Paragraph(esc(detail.product.name), cell_style),
            Paragraph(str(detail.quantity),     cell_r),
            Paragraph(f'${detail.unit_price}',  cell_r),
            Paragraph(f'${detail.subtotal}',    cell_r),
        ])

    num_data_rows = len(detail_rows)

    detail_rows.append(['', '', Paragraph('Subtotal:',   tot_lbl), Paragraph(f'${invoice.subtotal}', tot_val)])
    detail_rows.append(['', '', Paragraph('IVA (15%):', tot_lbl), Paragraph(f'${invoice.tax}',      tot_val)])
    detail_rows.append(['', '', Paragraph('TOTAL:',      grand_lbl), Paragraph(f'${invoice.total}', grand_val)])

    det_table = Table(detail_rows, colWidths=col_w, repeatRows=1)
    det_table.setStyle(TableStyle([
        ('BACKGROUND',    (0, 0),              (-1, 0),               colors.HexColor('#1f4788')),
        ('LINEBELOW',     (0, 0),              (-1, 0),               2, colors.HexColor('#1f4788')),
        ('ROWBACKGROUNDS',(0, 1),              (-1, num_data_rows - 1), [colors.white, colors.HexColor('#f0f0f0')]),
        ('GRID',          (0, 0),              (-1, num_data_rows - 1), 0.5, colors.HexColor('#cccccc')),
        ('LINEABOVE',     (2, num_data_rows),  (3, num_data_rows),    1, colors.HexColor('#1f4788')),
        ('BACKGROUND',    (2, num_data_rows + 2), (3, num_data_rows + 2), colors.HexColor('#fff3cd')),
        ('BOX',           (2, num_data_rows + 2), (3, num_data_rows + 2), 1.5, colors.HexColor('#1f4788')),
        ('VALIGN',        (0, 0),              (-1, -1),              'MIDDLE'),
        ('LEFTPADDING',   (0, 0),              (-1, -1),              8),
        ('RIGHTPADDING',  (0, 0),              (-1, -1),              8),
        ('TOPPADDING',    (0, 0),              (-1, -1),              7),
        ('BOTTOMPADDING', (0, 0),              (-1, -1),              7),
    ]))
    elements.append(det_table)

    elements.append(Spacer(1, 0.4 * inch))
    foot_style = ParagraphStyle(
        'Foot', parent=styles['Normal'],
        fontSize=8, textColor=colors.grey, alignment=1,
    )
    elements.append(Paragraph(
        f'Documento generado el {datetime.now().strftime("%d/%m/%Y a las %H:%M")}',
        foot_style,
    ))

    doc.build(elements)
    buffer.seek(0)

    response = HttpResponse(buffer.read(), content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="factura_{invoice.id}.pdf"'
    return response


# ============================================================
# GLOBAL SEARCH - TODOS LOS ROLES
# ============================================================
@login_required
def global_search(request):
    q = request.GET.get('q', '').strip()
    invoices = customers = products = suppliers = []

    if q:
        # Verificar permisos para búsqueda
        user_groups = list(request.user.groups.values_list('name', flat=True))
        is_admin = request.user.is_superuser or 'Administrador' in user_groups
        is_vendedor = 'Vendedor' in user_groups
        is_analista = 'Analista de Compras' in user_groups

        invoices = Invoice.objects.select_related('customer').filter(
            Q(customer__first_name__icontains=q) |
            Q(customer__last_name__icontains=q) |
            Q(customer__dni__icontains=q)
        )[:10]
        try:
            invoices = list(invoices) + list(
                Invoice.objects.select_related('customer').filter(id=int(q))[:1]
            )
        except (ValueError, TypeError):
            pass

        customers = Customer.objects.filter(
            Q(first_name__icontains=q) |
            Q(last_name__icontains=q) |
            Q(dni__icontains=q) |
            Q(email__icontains=q)
        )[:10]

        # Solo administradores y analistas pueden buscar productos
        if is_admin or is_analista:
            products = Product.objects.filter(
                Q(name__icontains=q) |
                Q(description__icontains=q)
            )[:10]

        # Solo administradores y analistas pueden buscar proveedores
        if is_admin or is_analista:
            suppliers = Supplier.objects.filter(
                Q(name__icontains=q) |
                Q(contact_name__icontains=q) |
                Q(email__icontains=q)
            )[:10]

    total = len(invoices) + len(list(customers)) + len(list(products)) + len(list(suppliers))

    return render(request, 'billing/search_results.html', {
        'q': q,
        'invoices': invoices,
        'customers': customers,
        'products': products,
        'suppliers': suppliers,
        'total': total,
    })
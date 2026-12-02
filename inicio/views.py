import re

from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404, redirect, render

from admin_panel.models import Experiencia, Servicio
from usuarios.models import Establecimiento, Usuario

from .forms import SolicitudMiembroForm

from django.core.paginator import Paginator


def pagina_inicio(request):
    return render(request, 'index/inicio.html')


def hazte_miembro(request):
    form = SolicitudMiembroForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        tipos_hospedaje = ('Hotel','Glamping','Cabaña', 'Hostal')
        datos = form.cleaned_data
        rol = 'ADMIN_H' if datos['tipo_establecimiento'] in tipos_hospedaje else 'ADMIN_R'

        try:
            with transaction.atomic():
                usuario = Usuario.objects.create_user(
                    email=datos['email_contacto'],
                    password=None,
                    first_name=datos['nombre_propietario'].strip(),
                    telefono=datos['telefono'],
                    rol=rol,
                    is_active=False,
                )
                Establecimiento.objects.create(
                    usuario=usuario,
                    nombre=datos['nombre_establecimiento'].strip(),
                    tipo=datos['tipo_establecimiento'],
                    direccion=datos['direccion'].strip(),
                    ciudad=datos['ciudad'].strip(),
                    descripcion=datos['descripcion'].strip(),
                    rtn=datos.get('rnt_file'),
                    licencia_sanitaria=datos.get('sanidad_file'),
                    camara_comercio=datos.get('camara_comercio_file'),
                    is_active=False,
                    estado_revision='pendiente',
                )
        except IntegrityError:
            form.add_error('email_contacto', 'Ya existe una cuenta registrada con este correo.')
        else:
            messages.success(request, 'Tu solicitud fue enviada. Te notificaremos por correo cuando sea revisada.')
            return redirect('hazte_miembro')

    return render(request, 'index/Formulario_hazte_miembro.html', {'form': form})

#PAGINA PRINCIPAL HOSPEDAJE: consultar a la base de datos y filtrar únicamente los establecimientos cuyo tipo sea 'Hotel'
def pagina_hospedaje(request):
    """
    Gestiona el filtrado dinámico y la paginación de establecimientos de hospedaje.
    """
    ciudad_seleccionada = request.GET.get('ciudad', '').strip()
    fecha_seleccionada = request.GET.get('fecha', '').strip()
    tipos_seleccionados = [t for t in request.GET.getlist('tipo') if t]
    servicios_seleccionados = request.GET.getlist('servicios')

    tipos_hospedaje = ['Hotel', 'Cabaña', 'Glamping', 'Hostal']
    base_hospedajes = Establecimiento.objects.filter(tipo__in=tipos_hospedaje, estado_revision="aprobada", is_active=True )

    ciudades_disponibles = (
        base_hospedajes.exclude(ciudad__isnull=True)
        .exclude(ciudad__exact='')
        .values_list('ciudad', flat=True)
        .distinct()
        .order_by('ciudad')
    )

    establecimientos = base_hospedajes.prefetch_related('servicios')

    if ciudad_seleccionada:
        establecimientos = establecimientos.filter(ciudad__iexact=ciudad_seleccionada)

    if tipos_seleccionados:
        establecimientos = establecimientos.filter(tipo__in=tipos_seleccionados)

    if servicios_seleccionados:
        for servicio_id in servicios_seleccionados:
            establecimientos = establecimientos.filter(servicios__id=servicio_id)

    establecimientos = establecimientos.distinct()

    # ==========================================
    # PAGINACIÓN (6 establecimientos por página)
    # ==========================================
    paginator = Paginator(establecimientos, 6)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    total_hoteles = base_hospedajes.filter(tipo__iexact='Hotel').count()
    total_cabanas = base_hospedajes.filter(tipo__iexact='Cabaña').count()
    total_glamping = base_hospedajes.filter(tipo__iexact='Glamping').count()
    total_hostales = base_hospedajes.filter(tipo__iexact='Hostal').count()

    servicios_disponibles = Servicio.objects.annotate(
        total_hospedajes=Count(
            'servicios_establecimiento',
            filter=Q(servicios_establecimiento__tipo__in=tipos_hospedaje,servicios_establecimiento__estado_revision='aprobada', servicios_establecimiento__is_active=True)
        )
    )

    context = {
        'hoteles': page_obj,  # Pasamos el objeto paginado
        'page_obj': page_obj,
        'ciudades_disponibles': ciudades_disponibles,
        'tipos_hospedaje': tipos_hospedaje,
        'servicios_disponibles': servicios_disponibles,
        'total_hoteles': total_hoteles,
        'total_cabanas': total_cabanas,
        'total_glamping': total_glamping,
        'total_hostales': total_hostales,
        'ciudad_seleccionada': ciudad_seleccionada,
        'fecha_seleccionada': fecha_seleccionada,
        'tipos_seleccionados': tipos_seleccionados,
        'servicios_seleccionados': servicios_seleccionados,
    } 
    
    
    return render(request, 'index/hospedaje.html', context)

def pagina_experiencias(request):
    experiencias = list(
        Experiencia.objects.filter(estado='Activo').order_by('-creado_en')
    )
    categoria = request.GET.get('tipo', '')
    rango_precio = request.GET.get('precio', '')

    if categoria:
        experiencias = [
            experiencia for experiencia in experiencias
            if experiencia.tipo == categoria
        ]

    rangos_precio = {
        'hasta-50000': (0, 50000),
        '50000-80000': (50000, 80000),
        'mas-80000': (80000, None),
    }
    if rango_precio in rangos_precio:
        minimo, maximo = rangos_precio[rango_precio]
        experiencias_filtradas = []
        for experiencia in experiencias:
            digitos_precio = re.sub(r'\D', '', experiencia.precio)
            if not digitos_precio:
                continue
            precio_numerico = int(digitos_precio)
            if precio_numerico >= minimo and (
                maximo is None or precio_numerico <= maximo
            ):
                experiencias_filtradas.append(experiencia)
        experiencias = experiencias_filtradas

    return render(request, 'index/experiencias.html', {
        'experiencias': experiencias,
        'tipo_seleccionado': categoria,
        'precio_seleccionado': rango_precio,
        'tipos_experiencia': Experiencia.TIPO_CHOICES,
        'fecha_seleccionada': request.GET.get('fecha', ''),
        'hay_mas_experiencias': len(experiencias) > 4,
    })


def detalle_experiencia(request, pk):
    experiencia = get_object_or_404(
        Experiencia.objects.prefetch_related('servicios'),
        pk=pk,
        estado='Activo',
    )
    Experiencia.objects.filter(pk=experiencia.pk).update(visitas=F('visitas') + 1)
    experiencia.refresh_from_db(fields=['visitas'])
    return render(request, 'index/experiencia_detalle.html', {
        'experiencia': experiencia,
    })

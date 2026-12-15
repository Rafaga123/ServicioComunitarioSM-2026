// Contenido de la página de ayuda.
//
// Cada módulo se muestra solo si el rol de la sesión puede abrir su ruta
// (services/auth.js). Dentro de un módulo, un proceso puede limitarse con
// `roles` y/o `especialidades`; si no se indica nada, lo ve cualquier usuario
// que tenga acceso al módulo.
//
// El texto está pensado para personas sin conocimientos técnicos: explica qué
// hace cada pantalla, en qué orden se usan los botones y qué reglas conviene
// tener en cuenta.

export const MODULO_GENERAL = {
  id: 'general',
  nombre: 'Acceso y cuenta',
  descripcion:
    'Lo básico para entrar, moverte y salir del sistema con seguridad.',
  procesos: [
    {
      id: 'iniciar-sesion',
      titulo: 'Iniciar sesión',
      resumen:
        'Entra con el usuario y la contraseña que te entregó el administrador.',
      pasos: [
        'Abre la dirección del sistema que te indicó el colegio.',
        'Escribe tu nombre de usuario y tu contraseña. Respeta mayúsculas y minúsculas.',
        'Pulsa «Iniciar sesión». Si los datos son correctos, entrarás directamente al Dashboard.',
        'Si la contraseña es incorrecta o la sesión venció, el sistema te pedirá que vuelvas a intentarlo.',
      ],
      notas: [
        'Si olvidaste tu contraseña, pide al administrador que te la restablezca.',
        'No compartas tu usuario ni tu contraseña: todo lo que se registre quedará asociado a tu cuenta.',
      ],
    },
    {
      id: 'navegar',
      titulo: 'Moverte por el sistema',
      resumen:
        'El menú lateral muestra únicamente los módulos que tu rol tiene permitidos.',
      pasos: [
        'Usa el menú de la izquierda para cambiar de módulo. El módulo actual aparece resaltado.',
        'En la parte superior derecha tienes el botón «Ayuda» para volver a esta guía.',
        'Si escribes en el navegador la dirección de un módulo que no te corresponde, el sistema te devolverá al Dashboard.',
        'En pantallas pequeñas, abre el menú con el botón de tres líneas de la barra superior.',
      ],
      notas: [
        'Los módulos visibles dependen de tu rol, tu nivel y, en el caso de coordinación, de tu especialidad.',
        'Si necesitas acceso a otro módulo, solicítalo al administrador.',
      ],
    },
    {
      id: 'cerrar-sesion',
      titulo: 'Cerrar sesión',
      resumen:
        'Sal del sistema cuando termines, sobre todo si usas un equipo compartido.',
      pasos: [
        'Baja hasta el final del menú lateral.',
        'Pulsa «Cerrar sesión».',
        'El sistema cierra tu sesión, invalida el acceso y vuelve a la pantalla de inicio de sesión.',
      ],
      notas: [
        'El cierre de sesión queda registrado en Auditoría.',
        'Si cierras la pestaña sin pulsar «Cerrar sesión», tu sesión puede seguir activa hasta que venza.',
      ],
    },
    {
      id: 'inactividad',
      titulo: 'Cierre automático por inactividad',
      resumen:
        'Si el sistema no detecta actividad durante 15 minutos, cierra la sesión por seguridad.',
      pasos: [
        'Mover el ratón, escribir, usar la rueda o tocar la pantalla cuenta como actividad y reinicia el contador.',
        'Si pasas 15 minutos sin interactuar, el sistema cierra la sesión automáticamente.',
        'Al volver a la pestaña, el sistema comprueba el tiempo transcurrido y puede pedirte que inicies sesión otra vez.',
      ],
      notas: [
        'Guarda los cambios antes de alejarte del equipo.',
        'Este cierre también queda registrado en Auditoría.',
      ],
    },
  ],
}

export const MODULOS_AYUDA = [
  {
    id: 'dashboard',
    ruta: 'dashboard',
    nombre: 'Dashboard',
    descripcion:
      'Es la primera pantalla después de iniciar sesión. Resume la actividad de tu área y te lleva a la tarea más frecuente.',
    procesos: [
      {
        id: 'dashboard-general',
        titulo: 'Entender el panel de control',
        resumen:
          'El Dashboard reúne indicadores, gráficos y listas de tu área en una sola pantalla.',
        pasos: [
          'Al entrar al sistema verás el Dashboard con un saludo y los datos de tu cuenta.',
          'Las tarjetas de la parte superior muestran los números más importantes de tu rol.',
          'Los bloques de abajo amplían esa información con gráficos, listas y resúmenes.',
          'El botón verde de la esquina superior derecha te lleva directamente a la tarea que más vas a usar.',
          'Si un bloque no carga, pulsa «Reintentar» para volver a consultar la información.',
        ],
        notas: [
          'La información se actualiza cada vez que entras al Dashboard.',
          'Los datos que ves corresponden al nivel educativo de tu cuenta, salvo el administrador, que puede consultar ambos niveles.',
        ],
      },
      {
        id: 'dashboard-admin',
        titulo: 'Panel del administrador',
        roles: ['ADMINISTRADOR'],
        resumen:
          'Muestra el estado general del colegio, las cuentas de usuario y los últimos movimientos del sistema.',
        pasos: [
          'Revisa las tarjetas superiores: usuarios activos, coordinadores, secretarías y movimientos de auditoría.',
          'En «Resumen institucional» verás estudiantes, representantes, secciones, docentes, asignaturas y horarios del período activo.',
          'En «Movimientos recientes» aparecen las últimas acciones registradas; el enlace «Ver auditoría» abre el historial completo.',
          'En «Comunidad por nivel» se comparan Escuela y Liceo por cantidad de estudiantes y secciones.',
          'El botón «Gestionar usuarios» te lleva al módulo de cuentas.',
        ],
        notas: [
          'Este panel es exclusivo del rol Administrador.',
          'Los totales se calculan sobre los registros activos del período lectivo en curso.',
        ],
      },
      {
        id: 'dashboard-secretaria',
        titulo: 'Panel de Secretaría',
        roles: ['SECRETARIA'],
        resumen:
          'Se concentra en los retardos, las salidas y los estudiantes que están acumulando pases.',
        pasos: [
          'Revisa «Retardos de hoy» y «Retardos de la semana» para ver el movimiento de entradas.',
          'Las tarjetas «Estudiantes en alerta» y «Estudiantes bloqueados» cuentan a quienes tienen 2 o más y 3 o más pases de entrada en el mes.',
          'En «Retardos por día» puedes comparar el movimiento de lunes a hoy.',
          'En «Estudiantes en alerta» aparece el detalle de cada estudiante y cuántos pases lleva de 3.',
          'El botón «Registrar retardo» abre directamente la pantalla de Pases.',
        ],
        notas: [
          'El contador de alerta usa los pases de entrada del mes actual.',
          'La información corresponde únicamente al nivel de tu cuenta.',
        ],
      },
      {
        id: 'dashboard-coordinador',
        titulo: 'Panel de coordinación',
        roles: ['COORDINADOR'],
        resumen:
          'Resume las incidencias reportadas y su distribución por tipo y gravedad.',
        pasos: [
          'Revisa las tarjetas superiores: incidencias en total, conductuales, académicas y graves.',
          'En «Incidencias por categoría» se compara la cantidad de reportes conductuales y académicos.',
          'En «Distribución por gravedad» se muestra qué proporción de los reportes son leves o graves.',
          'En «Reportes recientes» aparecen los últimos registros; el enlace «Ver todos» abre el historial completo.',
          'El botón «Generar reporte» abre el formulario de un nuevo reporte.',
        ],
        notas: [
          'La coordinación conductual y la académica comparten este panel, pero cada una opera dentro de su área.',
          'La información corresponde únicamente al nivel de tu cuenta.',
        ],
      },
    ],
  },
  {
    id: 'pases',
    ruta: 'pases',
    nombre: 'Pases',
    descripcion:
      'Registra las entradas por retardo y las salidas de los estudiantes, controla el límite mensual y consulta el historial.',
    procesos: [
      {
        id: 'pases-buscar',
        titulo: 'Buscar y seleccionar un estudiante',
        resumen:
          'Todo pase empieza por identificar al estudiante con su cédula, nombre o apellido.',
        pasos: [
          'Entra a «Pases» desde el menú lateral.',
          'En la tarjeta «Registrar pase», escribe la cédula, el nombre o el apellido del estudiante.',
          'Pulsa «Buscar» o espera a que aparezcan las sugerencias.',
          'Haz clic en el estudiante correcto. El sistema completa su nombre, grado, sección y nivel.',
          'Si te equivocaste, pulsa «Limpiar» para empezar otra búsqueda.',
        ],
        notas: [
          'Solo aparecen estudiantes activos de tu nivel educativo.',
          'Si el estudiante no aparece, revisa cómo escribiste el dato o confirma en Gestión Académica que esté registrado y activo.',
        ],
      },
      {
        id: 'pases-entrada',
        titulo: 'Registrar una entrada por retardo',
        resumen:
          'La entrada se usa cuando el estudiante llega tarde y el motivo permitido es «Retardo».',
        pasos: [
          'Selecciona al estudiante.',
          'En «Tipo y motivo» elige «Entrada»; el motivo será «Retardo».',
          'Revisa la fecha y la hora. Puedes corregirlas si el pase corresponde a otro momento del día.',
          'El sistema muestra automáticamente la asignatura y el docente según el horario. Si no encuentra una clase, el pase se puede guardar igualmente.',
          'Pulsa «Registrar pase». El mensaje verde confirma que quedó guardado y el historial se actualiza.',
        ],
        notas: [
          'La entrada solo admite el motivo «Retardo».',
          'El sistema avisa cuando el pase se acerca al límite: al registrar el segundo indica cuántos quedan y al llegar a tres activa la autorización.',
        ],
      },
      {
        id: 'pases-salida',
        titulo: 'Registrar una salida',
        resumen:
          'La salida se usa cuando el estudiante se retira antes de terminar la jornada.',
        pasos: [
          'Selecciona al estudiante.',
          'En «Tipo y motivo» elige «Salida».',
          'Marca el motivo: «Retirado por representante» o «Malestar de salud».',
          'Revisa la fecha y la hora.',
          'Pulsa «Registrar pase».',
        ],
        notas: [
          'La salida no pide el nombre del representante; sus datos aparecen en la tarjeta «Datos del representante».',
          'Si el estudiante no tiene representante registrado, el sistema lo indica, pero el pase se puede guardar igualmente.',
          'La asignatura y el docente también se completan automáticamente cuando hay horario registrado.',
        ],
      },
      {
        id: 'pases-limite',
        titulo: 'Controlar el límite de 3 pases al mes',
        resumen:
          'El sistema permite hasta 3 pases del mismo tipo por estudiante en el mes; desde el cuarto pide autorización.',
        pasos: [
          'El sistema cuenta por separado los pases de entrada y los de salida de cada estudiante en el mes calendario.',
          'Los primeros 3 pases del mismo tipo no piden autorización.',
          'Al llegar a 3, aparece un aviso y se habilita el campo «Autorizado por el directivo» para el siguiente pase.',
          'Desde el cuarto pase del mismo tipo en el mismo mes, escribe el nombre de quien autoriza y guarda.',
          'La tarjeta «Pases del estudiante» muestra el contador del tipo seleccionado: 2 de 3, 3 de 3, etc.',
        ],
        notas: [
          'Los pases eliminados dejan de contar para el límite.',
          'Al editar un pase, el sistema recalcula el límite sin contar el pase que estás corrigiendo.',
          'El conteo se reinicia al cambiar de mes calendario.',
        ],
      },
      {
        id: 'pases-consulta',
        titulo: 'Consultar los pases y el representante del estudiante',
        resumen:
          'Al seleccionar un estudiante, el sistema muestra su historial y los datos de contacto de su representante.',
        pasos: [
          'Busca y selecciona al estudiante.',
          'En «Pases del estudiante» verás cuántos pases lleva del tipo seleccionado y la lista de pases registrados.',
          'En «Datos del representante» aparecen el nombre y el teléfono de contacto.',
          'Usa «Ver», «Editar» o «Eliminar» en cada fila para trabajar con un pase concreto.',
        ],
        notas: [
          'La lista de pases del estudiante muestra los registros más recientes.',
          'Si el estudiante no tiene representante, la tarjeta lo indica expresamente.',
        ],
      },
      {
        id: 'pases-detalle',
        titulo: 'Ver el detalle, adjuntar archivos y exportar PDF',
        resumen:
          'Cada pase tiene una ficha con todos sus datos y la opción de guardar un comprobante.',
        pasos: [
          'En «Pases del estudiante» o en «Historial de pases», pulsa «Ver» en el pase.',
          'La ventana muestra el estudiante, los datos del pase, el autorizador y el representante.',
          'Para adjuntar un comprobante, pulsa «Adjuntar archivo». Se aceptan imágenes JPG, JPEG, PNG, WebP y documentos PDF de hasta 5 MB.',
          'Puedes descargar el adjunto con «Descargar» o quitarlo con «Quitar».',
          'Pulsa «Exportar PDF» para descargar una copia imprimible del pase.',
        ],
        notas: [
          'Cada pase admite un solo adjunto.',
          'El sistema verifica que el archivo sea realmente del tipo indicado; un archivo renombrado con otra extensión será rechazado.',
          'La descarga del PDF y del adjunto queda registrada en Auditoría.',
        ],
      },
      {
        id: 'pases-editar',
        titulo: 'Corregir o eliminar un pase',
        resumen:
          'Si un pase se registró con un error, puedes editarlo o darlo de baja.',
        pasos: [
          'Busca el pase en el historial y pulsa «Editar» o «Eliminar».',
          'Al editar puedes cambiar el tipo, el motivo, la fecha, la hora y el autorizador. Pulsa el botón de guardar para aplicar los cambios.',
          'Al eliminar, el sistema pide confirmación. El pase deja de mostrarse y deja de contar para el límite.',
        ],
        notas: [
          'Las correcciones y eliminaciones quedan registradas en Auditoría.',
          'Si el pase tiene un adjunto, puedes reemplazarlo o quitarlo desde la ventana «Ver».',
          'Eliminar un pase no borra el historial de auditoría de esa acción.',
        ],
      },
      {
        id: 'pases-historial',
        titulo: 'Buscar en el historial de pases',
        resumen:
          'El historial permite encontrar pases por estudiante, tipo o motivo.',
        pasos: [
          'Baja hasta la tarjeta «Historial de pases».',
          'Escribe en el buscador para filtrar por estudiante o cédula.',
          'Usa los selectores para filtrar por tipo (Entrada o Salida) o por motivo.',
          'Revisa la tabla: fecha, hora, estudiante, motivo, docente y tipo.',
          'Usa los controles de paginación para avanzar o retroceder entre páginas.',
        ],
        notas: [
          'Los filtros se pueden combinar.',
          'El historial muestra únicamente los pases de tu nivel educativo.',
          'Si no aparece ningún resultado, prueba a quitar los filtros.',
        ],
      },
    ],
  },
  {
    id: 'reportes',
    ruta: 'reportes',
    nombre: 'Reportes',
    descripcion:
      'Registra incidencias conductuales y académicas, consulta su ficha y descarga comprobantes en PDF.',
    procesos: [
      {
        id: 'reportes-historial',
        titulo: 'Consultar el historial de reportes',
        resumen:
          'El historial reúne todos los reportes y permite filtrarlos por estudiante, gravedad y tipo.',
        pasos: [
          'Entra a «Reportes». Verás el «Historial de reportes».',
          'Revisa los indicadores de la parte superior: total, cantidad en la página, graves y adjuntos.',
          'Usa «Buscar estudiante» para filtrar por cédula, nombre o apellido.',
          'Filtra por gravedad (leve o grave) o por tipo (conductual o académico).',
          'Si eres administrador, también puedes filtrar por nivel (Escuela o Liceo).',
          'Pulsa «Limpiar todo» para quitar todos los filtros.',
        ],
        notas: [
          'La tabla muestra los reportes que coinciden con los filtros y usa paginación.',
          'Cada fila indica el tipo, la gravedad, el docente, la asignatura y un resumen de la incidencia.',
        ],
      },
      {
        id: 'reportes-nuevo',
        titulo: 'Crear un nuevo reporte',
        resumen:
          'El formulario se completa en tres pasos: estudiante, datos del incidente y descripción.',
        pasos: [
          'Pulsa «Nuevo reporte» en la esquina superior derecha.',
          'Paso 1: busca y selecciona al estudiante. El período lectivo se completa solo.',
          'Paso 2: elige la gravedad (leve = falta menor, grave = falta mayor).',
          'Elige el tipo de reporte: conductual o académico.',
          'Completa la fecha y la hora. El docente y la asignatura se completan solos: en Liceo según el horario y en Escuela según el docente titular de la sección.',
          'Paso 3: describe la incidencia y el derecho a la defensa (Art. 88, LOPNNA).',
          'Adjunta una imagen o un PDF si necesitas respaldo; es opcional.',
          'Pulsa «Registrar reporte». El mensaje de confirmación muestra el número asignado.',
        ],
        notas: [
          'Los reportes no tienen límite mensual.',
          'El reporte queda disponible de inmediato en el historial.',
          'Si falta un dato obligatorio, el sistema lo indica antes de guardar.',
        ],
      },
      {
        id: 'reportes-conductual',
        titulo: 'Completar un reporte conductual',
        resumen:
          'Los reportes conductuales exigen artículo, reglamento y derecho a la defensa.',
        pasos: [
          'Elige la gravedad del incidente.',
          'Selecciona el tipo «Conductual».',
          'Elige el artículo del reglamento. Solo aparecen los artículos que corresponden a la gravedad seleccionada.',
          'Marca el reglamento aplicable.',
          'Completa la fecha, la hora, la descripción de la incidencia y el derecho a la defensa.',
          'Adjunta una evidencia si la tienes y pulsa «Registrar reporte».',
        ],
        notas: [
          'La gravedad del reporte debe coincidir con la gravedad del artículo.',
          'Si no hay artículos registrados para esa gravedad, el sistema lo avisa y no permite guardar.',
          'El número y el texto del artículo se toman del catálogo del sistema.',
        ],
      },
      {
        id: 'reportes-academico',
        titulo: 'Completar un reporte académico',
        resumen:
          'Los reportes académicos no llevan artículo ni reglamento, pero sí gravedad y derecho a la defensa.',
        pasos: [
          'Elige la gravedad del incidente.',
          'Selecciona el tipo «Académico».',
          'Completa la fecha y la hora.',
          'Escribe la descripción de la incidencia y el derecho a la defensa.',
          'Adjunta una evidencia si la tienes y pulsa «Registrar reporte».',
        ],
        notas: [
          'No se pide artículo ni reglamento para los reportes académicos.',
          'La gravedad sigue siendo obligatoria.',
        ],
      },
      {
        id: 'reportes-ficha',
        titulo: 'Consultar la ficha y exportar un reporte',
        resumen:
          'La ficha muestra toda la información del reporte y permite descargar el adjunto o generar un PDF.',
        pasos: [
          'En el historial, pulsa «Ver» en el reporte.',
          'La ficha muestra el estudiante, la clasificación, la descripción, el adjunto y el derecho a la defensa.',
          'Descarga el adjunto con «Descargar».',
          'Pulsa «Exportar PDF» para generar el documento imprimible.',
          'Cierra la ficha con «Cerrar».',
        ],
        notas: [
          'Desde la ficha también puedes editar o eliminar el reporte si tu rol lo permite.',
          'Si el reporte no tiene adjunto, la ficha lo indica expresamente.',
        ],
      },
      {
        id: 'reportes-editar',
        titulo: 'Editar o eliminar un reporte',
        resumen:
          'Un reporte se puede corregir o dar de baja desde el historial o desde su ficha.',
        pasos: [
          'Pulsa «Editar» en la fila del reporte o en su ficha.',
          'Corrige los datos necesarios y pulsa «Guardar cambios».',
          'Para eliminarlo, abre la ficha y pulsa «Eliminar».',
          'Confirma la baja en la ventana de confirmación.',
        ],
        notas: [
          'La baja hace que el reporte deje de aparecer en el historial.',
          'La eliminación no se puede deshacer desde la interfaz.',
          'Las ediciones y eliminaciones quedan registradas en Auditoría.',
        ],
      },
    ],
  },
  {
    id: 'gestion-academica',
    ruta: 'gestion-academica',
    nombre: 'Gestión Académica',
    descripcion:
      'Administra secciones, estudiantes, representantes, docentes, asignaturas, horarios y períodos lectivos del colegio.',
    procesos: [
      {
        id: 'gestion-consultar',
        titulo: 'Consultar los listados',
        resumen:
          'El módulo se organiza en pestañas y cada una muestra un tipo de registro.',
        pasos: [
          'Entra a «Gestión Académica». Verás las pestañas Secciones, Estudiantes, Representantes y Docentes; si trabajas con Liceo o administras ambos niveles, también Asignaturas y Horarios. Si eres administrador, además verás Períodos.',
          'Elige la pestaña que necesitas. El número junto al nombre indica cuántos registros hay.',
          'Usa el buscador para encontrar por nombre, cédula o descripción según la pestaña.',
          'Ajusta el año, la sección, el período o la cantidad por página según la pestaña; el administrador también puede elegir el nivel.',
          'Revisa la tabla y usa la paginación para moverte entre páginas.',
        ],
        notas: [
          'Las cuentas de Escuela no ven las pestañas Asignaturas ni Horarios, porque son datos de Liceo.',
          'La pestaña Períodos solo la ve el administrador.',
          'Secretaría puede consultar y exportar, pero no crear, editar ni eliminar.',
          'Administrador y Coordinador Académico pueden gestionar los registros.',
          'Los listados muestran el nivel de tu cuenta; el Administrador puede elegir Escuela o Liceo.',
        ],
      },
      {
        id: 'gestion-secciones',
        titulo: 'Gestionar secciones',
        roles: ['ADMINISTRADOR', 'COORDINADOR'],
        resumen:
          'Las secciones son la base para ubicar estudiantes y armar horarios.',
        pasos: [
          'Abre la pestaña «Secciones». Verás los grados agrupados por nivel y el estado de sus secciones.',
          'Si el grado no tiene secciones, pulsa «+ Crear sección única (U)» o «+ Crear secciones A y B», según la organización del colegio.',
          'Completa el grado, el formato y el período lectivo.',
          'En Escuela puedes elegir un docente titular para cada sección; es opcional.',
          'Guarda los datos. El sistema crea la sección U o las secciones A y B en una sola operación.',
          'Para modificar una sección, usa «Editar» o «Eliminar» en su tarjeta.',
        ],
        notas: [
          'Solo son válidos dos formatos: sección única (U) o secciones A y B juntas.',
          'No se puede eliminar una sección con estudiantes u horarios activos.',
          'El docente titular solo aplica a Escuela y debe ser un docente de Escuela.',
          'El grado, la letra y el período no se cambian al editar: si necesitas otro formato, elimina la sección y créala de nuevo.',
          'Desde la tarjeta de una sección de Liceo puedes abrir su horario.',
        ],
      },
      {
        id: 'gestion-estudiantes',
        titulo: 'Gestionar estudiantes',
        roles: ['ADMINISTRADOR', 'COORDINADOR'],
        resumen:
          'Cada estudiante queda vinculado a una sección y, opcionalmente, a un representante.',
        pasos: [
          'Abre la pestaña «Estudiantes» y pulsa «Nuevo estudiante».',
          'Completa la cédula, los nombres y apellidos y la fecha de nacimiento.',
          'Elige la sección y, si ya existe, el representante.',
          'Guarda el registro.',
          'Usa «Editar» o «Eliminar» en la fila para hacer cambios.',
        ],
        notas: [
          'La cédula es única entre los estudiantes activos.',
          'Un estudiante pertenece al nivel de su sección.',
          'Un estudiante puede tener un representante o ninguno.',
          'Al eliminar un estudiante se da de baja lógica: deja de aparecer en listados, pases y reportes nuevos, pero su historial se conserva.',
          'Tras cerrar Escuela, los egresados de 6.º Grado se eliminan del sistema; si un egresado pasa a Liceo, debe registrarse de nuevo como estudiante.',
        ],
      },
      {
        id: 'gestion-representantes',
        titulo: 'Gestionar representantes',
        roles: ['ADMINISTRADOR', 'COORDINADOR'],
        resumen:
          'Los representantes son los adultos de contacto de uno o varios estudiantes.',
        pasos: [
          'Abre la pestaña «Representantes» y pulsa «Nuevo representante».',
          'Completa los nombres, los apellidos y el teléfono.',
          'Guarda el registro.',
          'Para vincularlo con un estudiante, edita la ficha del estudiante y selecciona el representante.',
        ],
        notas: [
          'Los representantes no tienen cédula.',
          'Un representante puede tener varios estudiantes.',
          'Solo se muestran los representantes con estudiantes activos en tu nivel.',
        ],
      },
      {
        id: 'gestion-docentes',
        titulo: 'Gestionar docentes',
        roles: ['ADMINISTRADOR', 'COORDINADOR'],
        resumen:
          'Los docentes se registran con su cédula y su nivel educativo.',
        pasos: [
          'Abre la pestaña «Docentes» y pulsa «Nuevo docente».',
          'Completa la cédula, los nombres, los apellidos y el nivel (Escuela o Liceo).',
          'Guarda el registro.',
          'Usa «Editar» o «Eliminar» en la fila para hacer cambios.',
        ],
        notas: [
          'Un docente con dependencias activas (asignaturas, horarios o sección titular) no puede cambiar de nivel ni darse de baja.',
          'Solo los docentes de Liceo pueden asociarse a asignaturas.',
        ],
      },
      {
        id: 'gestion-asignaturas',
        titulo: 'Gestionar asignaturas',
        roles: ['ADMINISTRADOR', 'COORDINADOR'],
        niveles: ['LICEO'],
        resumen:
          'Las asignaturas pertenecen a un grado de Liceo y se vinculan con los docentes.',
        pasos: [
          'Abre la pestaña «Asignaturas» y pulsa «Nueva asignatura».',
          'Escribe el nombre de la asignatura.',
          'Elige el grado (7.º a 11.º) y el período.',
          'Asocia uno o varios docentes de Liceo si corresponde.',
          'Guarda el registro.',
        ],
        notas: [
          'Solo existen asignaturas para Liceo (grados 7 a 11).',
          'No puede repetirse el mismo nombre de asignatura en el mismo grado.',
          'Las cuentas de Escuela no ven esta pestaña.',
        ],
      },
      {
        id: 'gestion-asignaturas-consulta',
        titulo: 'Consultar asignaturas',
        roles: ['SECRETARIA'],
        niveles: ['LICEO'],
        resumen:
          'Secretaría puede revisar las asignaturas registradas por grado y período.',
        pasos: [
          'Abre la pestaña «Asignaturas».',
          'Elige el grado y el período en los filtros.',
          'Revisa la tabla: nombre de la asignatura, grado y docentes asociados.',
          'Usa «Por página» y la paginación para recorrer el listado.',
        ],
        notas: [
          'Esta pestaña es solo de consulta para Secretaría: no verás botones para crear, editar ni eliminar.',
          'Las cuentas de Escuela no ven esta pestaña porque las asignaturas son de Liceo.',
        ],
      },
      {
        id: 'gestion-horarios',
        titulo: 'Gestionar horarios',
        roles: ['ADMINISTRADOR', 'COORDINADOR'],
        niveles: ['LICEO'],
        resumen:
          'El horario se arma por sección, día y bloque académico, y solo aplica a Liceo.',
        pasos: [
          'Abre la pestaña «Horarios».',
          'Elige la sección de Liceo en el selector.',
          'La grilla muestra los días y los bloques. Pulsa una celda vacía para crear una clase.',
          'Selecciona la asignatura y el docente; el sistema solo ofrece opciones válidas.',
          'Guarda la clase.',
          'Usa una clase existente para editarla o eliminarla.',
          'Pulsa «Exportar horario» para descargar el PDF de esa sección.',
        ],
        notas: [
          'Solo aplica a Liceo y a bloques académicos; los recesos no se programan.',
          'No puede haber dos clases de la misma sección en el mismo bloque, día y período.',
          'Un docente no puede estar en dos secciones al mismo tiempo.',
          'La asignatura debe pertenecer al grado de la sección y el docente debe estar vinculado a ella.',
          'El titular de una sección no puede programarse en otra sección.',
        ],
      },
      {
        id: 'gestion-horarios-consulta',
        titulo: 'Consultar y exportar un horario',
        roles: ['SECRETARIA'],
        niveles: ['LICEO'],
        resumen:
          'Secretaría puede revisar la grilla semanal de una sección de Liceo y descargarla en PDF.',
        pasos: [
          'Abre la pestaña «Horarios».',
          'Elige la sección de Liceo en el selector.',
          'Revisa los días y bloques: asignatura y docente de cada clase.',
          'Pulsa «Exportar horario» para descargar el PDF de la sección.',
        ],
        notas: [
          'Esta pestaña es solo de consulta para Secretaría: no verás botones para crear, editar ni eliminar clases.',
          'Solo aplica a Liceo; las secciones de Escuela tienen horario corrido.',
          'La descarga del PDF queda registrada en Auditoría.',
        ],
      },
      {
        id: 'gestion-exportar',
        titulo: 'Exportar listados en PDF',
        resumen:
          'Los listados de estudiantes, representantes y docentes se pueden descargar para imprimir o archivar.',
        pasos: [
          'Elige la pestaña Estudiantes, Representantes o Docentes.',
          'Si eres administrador, selecciona Escuela o Liceo en el filtro de nivel; si no, se exporta el nivel de tu cuenta.',
          'Para estudiantes también puedes elegir el año y la sección.',
          'Pulsa «Exportar estudiantes», «Exportar representantes» o «Exportar docentes».',
          'El archivo PDF se descarga automáticamente.',
        ],
        notas: [
          'La búsqueda por texto no se incluye en el PDF: se exporta el listado del nivel y período elegidos.',
          'Si eres administrador y no hay un nivel seleccionado, el botón de exportar permanece deshabilitado.',
          'Antes de cerrar el año conviene descargar la nómina del grado terminal, porque el cierre no genera PDFs y los egresados de Escuela salen del sistema.',
          'La generación y descarga del PDF queda registrada en Auditoría.',
        ],
      },
      {
        id: 'gestion-periodos',
        titulo: 'Gestionar períodos lectivos',
        roles: ['ADMINISTRADOR'],
        resumen:
          'Permite crear períodos y activar el período en curso de cada nivel.',
        pasos: [
          'Entra a «Gestión Académica» y abre la pestaña «Períodos».',
          'Revisa la tabla: año lectivo, nivel y estado (Activo, Cerrado o Inactivo).',
          'Para crear un período, pulsa «Nuevo período», indica el año, el nivel y si debe quedar activo, y guarda.',
          'Para cambiar el período en curso de un nivel, pulsa «Activar» en un período inactivo y confirma la acción.',
        ],
        notas: [
          'Solo el administrador puede ver y usar esta pestaña.',
          'Al activar un período se desactiva el período activo actual del mismo nivel.',
          'Un período cerrado no se puede activar, y el año de un período no se edita desde aquí.',
          'Cerrar un período se hace desde «Promoción Escolar», no desde esta pestaña.',
          'Si activas otro período, el anterior deja de poder cerrarse desde Promoción.',
        ],
      },
    ],
  },
  {
    id: 'promocion',
    ruta: 'promocion',
    nombre: 'Promoción Escolar',
    descripcion:
      'Cierra el año lectivo, promueve a los estudiantes al siguiente grado y activa el nuevo período.',
    procesos: [
      {
        id: 'promocion-panel',
        titulo: 'Entender las tarjetas de cierre',
        resumen:
          'Cada nivel (Escuela y Liceo) tiene su propio período y su propio cierre.',
        pasos: [
          'Entra a «Promoción Escolar».',
          'Verás una tarjeta por cada nivel que puedes gestionar, con el período que se cerrará y el nuevo período que se activará.',
          'El estado «En curso» indica que el período está activo; «Cerrado» indica que ya se cerró.',
          'Cada nivel lo cierra el coordinador académico de ese nivel o el administrador.',
        ],
        notas: [
          'El cierre es definitivo: no se puede deshacer desde la interfaz.',
          'El cierre no genera PDFs; descarga las nóminas que necesites desde Gestión Académica antes de cerrar.',
          'El botón de cierre se bloquea cuando el período ya fue cerrado para evitar un doble cierre.',
        ],
      },
      {
        id: 'promocion-escuela',
        titulo: 'Cerrar el año de Escuela',
        niveles: ['ESCUELA'],
        resumen:
          'El cierre de Escuela promueve a los estudiantes al siguiente grado y egresa a 6.º Grado.',
        pasos: [
          'En la tarjeta «Escuela», pulsa «Revisar y cerrar año».',
          'Revisa el resumen por grado: cuántos estudiantes hay en cada grado y qué pasará con ellos (promueven, egresan o egresan y se eliminan).',
          'Si hay estudiantes que deben repetir, selecciona el grado y márcalos en «Repitientes (opcional)». Puedes marcar repitientes en cualquier grado.',
          'Escribe el año del período que vas a cerrar para confirmar.',
          'Pulsa «Confirmar cierre» y espera el resumen.',
        ],
        notas: [
          'Los estudiantes de 1.º a 5.º Grado promueven al siguiente grado. Los repitientes conservan su grado en el nuevo período.',
          'Los no marcados de 6.º Grado egresan y se eliminan del sistema. No pasan automáticamente a Liceo: si continúan estudios, deben registrarse manualmente en Gestión Académica.',
          'Antes de cerrar, descarga la nómina de 6.º Grado si la necesitas; el cierre no genera PDFs y los egresados salen del sistema.',
          'Al finalizar verás cuántos estudiantes fueron promovidos, egresados y retenidos, y cuántas secciones se crearon.',
          'Si otra persona cerró el período primero, el sistema avisa; recarga la página antes de intentar de nuevo.',
        ],
      },
      {
        id: 'promocion-liceo',
        titulo: 'Cerrar el año de Liceo',
        niveles: ['LICEO'],
        resumen:
          'El cierre de Liceo promueve a los estudiantes al siguiente año y egresa a 5.º Año.',
        pasos: [
          'En la tarjeta «Liceo», pulsa «Revisar y cerrar año».',
          'Revisa el resumen por grado: cuántos estudiantes hay en cada año y qué pasará con ellos (promueven o egresan).',
          'Si hay estudiantes que deben repetir, selecciona el grado y márcalos en «Repitientes (opcional)». Puedes marcar repitientes en cualquier grado.',
          'Escribe el año del período que vas a cerrar para confirmar.',
          'Pulsa «Confirmar cierre» y espera el resumen.',
        ],
        notas: [
          'Los estudiantes de 1.º a 4.º Año promueven al siguiente año. Los repitientes conservan su grado en el nuevo período.',
          'Los no marcados de 5.º Año egresan.',
          'El resumen muestra promovidos, egresados, retenidos, secciones y asignaturas creadas.',
          'Al igual que en Escuela, el cierre es definitivo y no se puede repetir.',
        ],
      },
      {
        id: 'promocion-repitientes',
        titulo: 'Marcar estudiantes repitientes',
        resumen:
          'Antes de confirmar el cierre puedes indicar quiénes repetirán su grado.',
        pasos: [
          'Al abrir la ventana de cierre, ve a «Repitientes (opcional)» y selecciona primero el grado que quieres revisar.',
          'El sistema carga los estudiantes activos de ese grado. Usa el buscador para encontrar por nombre, cédula o sección.',
          'Marca la casilla de cada estudiante que debe repetir el grado.',
          'Revisa el resumen de repitientes marcados por grado debajo de la lista.',
          'Si te equivocaste, pulsa «Limpiar» para desmarcar a todos.',
        ],
        notas: [
          'Puedes marcar repitientes en cualquier grado, no solo en el grado terminal.',
          'Al repetir, el sistema asigna una sección disponible: la misma letra si existe o la que tenga menos estudiantes.',
          'Los repitientes no se cuentan como promovidos ni como egresados. Los no marcados del grado terminal siguen la regla de egreso del nivel.',
        ],
      },
      {
        id: 'promocion-confirmar',
        titulo: 'Confirmar el cierre y leer el resultado',
        resumen:
          'El cierre solo se ejecuta cuando escribes el año correcto y confirmas.',
        pasos: [
          'Revisa el resumen por grado y los repitientes marcados antes de confirmar.',
          'Escribe el año del período que se cierra en el campo de confirmación.',
          'El botón «Confirmar cierre» se habilita cuando el año coincide.',
          'Pulsa el botón y espera a que termine el proceso.',
          'Revisa el resumen: estudiantes promovidos, egresados, repitientes retenidos, secciones y asignaturas creadas. En Escuela, recuerda que los egresados de 6.º Grado se eliminaron del sistema y deben registrarse de nuevo si pasan a Liceo.',
          'Si aparecen advertencias, léelas antes de continuar con otras tareas.',
        ],
        notas: [
          'La acción es definitiva y no se puede deshacer desde la interfaz.',
          'El botón queda bloqueado después del cierre para evitar una segunda ejecución.',
          'El cierre queda registrado en Auditoría.',
        ],
      },
    ],
  },
  {
    id: 'usuarios',
    ruta: 'usuarios',
    nombre: 'Usuarios',
    descripcion:
      'Crea y administra las cuentas de coordinación y secretaría del sistema.',
    procesos: [
      {
        id: 'usuarios-consultar',
        titulo: 'Consultar y filtrar usuarios',
        resumen:
          'La lista muestra las cuentas activas con su rol, nivel y especialidad.',
        pasos: [
          'Entra a «Usuarios». Verás la lista de cuentas.',
          'Escribe en el buscador para encontrar por nombre de usuario.',
          'Filtra por rol o por nivel para reducir la lista.',
          'Ajusta «Por página» si necesitas ver más registros.',
          'Revisa las columnas: usuario, rol, nivel, especialidad y acciones.',
        ],
        notas: [
          'Solo el Administrador puede entrar a este módulo.',
          'La cuenta del administrador actual aparece sin acciones de edición.',
          'Si no hay usuarios, el sistema ofrece crear el primero.',
        ],
      },
      {
        id: 'usuarios-crear',
        titulo: 'Crear un usuario',
        resumen:
          'Desde esta pantalla se crean cuentas de Coordinador o Secretaría.',
        pasos: [
          'Pulsa «Nuevo usuario».',
          'Escribe el nombre de usuario. Debe ser único entre las cuentas activas.',
          'Elige el rol: Coordinador o Secretaría.',
          'Elige el nivel: Escuela o Liceo.',
          'Si es Coordinador, elige la especialidad: Académica o Conductual.',
          'Escribe una contraseña de 8 a 72 caracteres y repítela.',
          'Pulsa «Guardar». La cuenta queda activa de inmediato.',
        ],
        notas: [
          'El rol Administrador no se crea desde aquí: se transfiere desde una cuenta existente.',
          'La especialidad define a qué módulos podrá acceder el coordinador.',
          'La contraseña debe tener entre 8 y 72 caracteres.',
        ],
      },
      {
        id: 'usuarios-editar',
        titulo: 'Editar un usuario',
        resumen:
          'Puedes cambiar el nombre, el rol, el nivel o la especialidad de una cuenta.',
        pasos: [
          'Pulsa el botón de edición en la fila del usuario.',
          'Cambia el nombre, el rol, el nivel o la especialidad según necesites.',
          'Pulsa «Guardar» para aplicar los cambios.',
        ],
        notas: [
          'No se puede editar al administrador desde esta pantalla.',
          'Cambiar el rol o el nivel modifica los módulos que verá el usuario en su próxima sesión.',
          'La contraseña no se cambia desde aquí; usa «Restablecer clave».',
        ],
      },
      {
        id: 'usuarios-clave',
        titulo: 'Restablecer la contraseña de un usuario',
        resumen:
          'El administrador puede asignar una nueva contraseña si el usuario la olvidó.',
        pasos: [
          'Pulsa la acción «Restablecer clave» en la fila del usuario.',
          'Escribe la nueva contraseña y confírmala.',
          'Pulsa el botón para guardar.',
        ],
        notas: [
          'La nueva contraseña debe tener entre 8 y 72 caracteres.',
          'Al restablecerla, se cierran todas las sesiones abiertas de ese usuario.',
          'No se puede restablecer la clave de otra cuenta administradora.',
        ],
      },
      {
        id: 'usuarios-baja',
        titulo: 'Dar de baja un usuario',
        resumen:
          'La baja desactiva la cuenta sin borrar físicamente su historial.',
        pasos: [
          'Pulsa la acción de eliminar en la fila del usuario.',
          'Lee la confirmación y pulsa «Eliminar».',
          'La cuenta deja de aparecer en la lista y ya no puede iniciar sesión.',
        ],
        notas: [
          'La baja no se puede deshacer desde la interfaz.',
          'No se puede dar de baja al administrador; primero hay que transferir el rol.',
          'La acción queda registrada en Auditoría.',
        ],
      },
      {
        id: 'usuarios-transferir',
        titulo: 'Transferir el rol de administrador',
        resumen:
          'Solo puede existir un administrador a la vez. La transferencia cambia el dueño del sistema.',
        pasos: [
          'Ubica la cuenta que será la nueva administradora.',
          'Pulsa la acción «Transferir administrador».',
          'Lee la advertencia: esa cuenta pasará a ser administradora y tu cuenta actual quedará dada de baja.',
          'Confirma la transferencia.',
          'El sistema cerrará tu sesión; inicia sesión con la nueva cuenta.',
        ],
        notas: [
          'La transferencia es definitiva y queda registrada en Auditoría.',
          'No se puede transferir el rol a la cuenta que ya es administradora.',
          'Antes de transferir, asegúrate de que la nueva cuenta tenga una contraseña segura y conocida.',
        ],
      },
      {
        id: 'usuarios-mi-cuenta',
        titulo: 'Actualizar mi cuenta',
        resumen:
          'El administrador puede cambiar su propio nombre de usuario y su contraseña.',
        pasos: [
          'Pulsa «Mi cuenta» en la parte superior del módulo.',
          'Para cambiar el nombre, edítalo y guarda los datos.',
          'Para cambiar la contraseña, escribe la actual, la nueva y la confirmación.',
          'Al cambiar la clave, el sistema cerrará todas tus sesiones y te pedirá entrar con la nueva.',
        ],
        notas: [
          'El nombre debe tener entre 1 y 100 caracteres y ser único entre las cuentas activas.',
          'La contraseña debe tener entre 8 y 72 caracteres.',
        ],
      },
    ],
  },
  {
    id: 'auditorias',
    ruta: 'auditorias',
    nombre: 'Auditoría',
    descripcion:
      'Consulta el historial de acciones del sistema y expórtalo para revisión o respaldo.',
    procesos: [
      {
        id: 'auditorias-consultar',
        titulo: 'Consultar el historial de acciones',
        resumen:
          'La auditoría registra automáticamente quién hizo cada cambio y cuándo.',
        pasos: [
          'Entra a «Auditoría». Verás la tabla de movimientos.',
          'Revisa las columnas: número, fecha y hora, usuario, acción, módulo y detalle.',
          'Usa la paginación para avanzar o retroceder entre páginas.',
          'Ajusta «Por página» si necesitas ver más registros a la vez.',
        ],
        notas: [
          'Solo el Administrador puede consultar la auditoría.',
          'La auditoría se llena sola: no se edita ni se elimina desde la interfaz.',
          'Se registran inicios y cierres de sesión, altas, cambios, bajas, cargas y descargas de archivos, generación de PDFs y cierres de año.',
        ],
      },
      {
        id: 'auditorias-filtrar',
        titulo: 'Filtrar los registros',
        resumen:
          'Puedes acotar la auditoría por usuario, módulo, acción o fecha.',
        pasos: [
          'Escribe el nombre de usuario en el campo «Usuario».',
          'Elige un módulo en la lista desplegable.',
          'Escribe o selecciona una acción, por ejemplo CREAR, ACTUALIZAR o ELIMINAR.',
          'Elige una fecha exacta en el campo «Fecha».',
          'Pulsa «Limpiar filtros» para volver a ver todos los registros.',
        ],
        notas: [
          'Los filtros se aplican automáticamente al cambiar de campo.',
          'La fecha filtra por el día exacto seleccionado.',
          'Puedes combinar varios filtros a la vez.',
        ],
      },
      {
        id: 'auditorias-leer',
        titulo: 'Entender cada registro',
        resumen:
          'Cada fila describe una acción concreta realizada por un usuario.',
        pasos: [
          '«N.º» indica la posición del registro en la página.',
          '«Fecha / hora» indica cuándo ocurrió la acción.',
          '«Usuario» indica quién la realizó.',
          '«Acción» muestra el tipo de operación: CREAR en verde, ACTUALIZAR en azul, ELIMINAR en rojo y otras acciones en amarillo.',
          '«Módulo» indica el área afectada y «Detalle» describe el cambio.',
        ],
        notas: [
          'Las fechas se muestran en formato local venezolano.',
          'Un mismo cambio puede generar más de un registro si afecta a varios datos.',
        ],
      },
      {
        id: 'auditorias-exportar',
        titulo: 'Exportar la auditoría a CSV',
        resumen:
          'El archivo CSV permite abrir la auditoría en Excel, LibreOffice o Google Sheets.',
        pasos: [
          'Aplica los filtros que necesites.',
          'Pulsa «Exportar CSV».',
          'Se descargará un archivo con todos los registros que coinciden con los filtros, no solo la página visible.',
        ],
        notas: [
          'El nombre del archivo incluye la fecha de descarga.',
          'El archivo conserva las columnas de la tabla: número, fecha y hora, usuario, acción, módulo y detalle.',
          'La exportación queda registrada en Auditoría.',
        ],
      },
    ],
  },
]

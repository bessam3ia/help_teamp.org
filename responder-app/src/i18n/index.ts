export interface Translations {
  app_title: string;
  priority_queue: string;
  map_view: string;
  list_view: string;
  sync_now: string;
  offline_badge: string;
  online_badge: string;
  triage_score: string;
  immediate_danger: string;
  headcount: string;
  needs: string;
  landmark: string;
  status: string;
  action_en_route: string;
  action_on_scene: string;
  action_deliver: string;
  action_block: string;
  reason_required: string;
  select_reason: string;
  notes_placeholder: string;
  submit_status: string;
  back_to_queue: string;
}

export const TRANSLATIONS: Record<string, Translations> = {
  en: {
    app_title: 'Global Help Responder',
    priority_queue: 'Assigned Priority Queue',
    map_view: 'Tactical Map',
    list_view: 'Incident List',
    sync_now: 'Sync Now',
    offline_badge: 'Offline Mode (Encrypted Cache Active)',
    online_badge: 'Online (Realtime Sync)',
    triage_score: 'Triage Score',
    immediate_danger: '🚨 IMMEDIATE LIFE THREAT / RESCUE',
    headcount: 'Affected Victims',
    needs: 'Needs',
    landmark: 'Landmark',
    status: 'Status',
    action_en_route: '🚚 Start En Route',
    action_on_scene: '📍 Arrived on Scene',
    action_deliver: '✅ Complete Delivery / Resolved',
    action_block: '❌ Report Obstacle / Blocked',
    reason_required: 'Reason code is mandatory to report obstruction.',
    select_reason: 'Select Reason Code',
    notes_placeholder: 'Enter field notes / obstacle description',
    submit_status: 'SUBMIT STATUS UPDATE',
    back_to_queue: '← Back to Priority Queue'
  },
  ar: {
    app_title: 'المستجيب الميداني للإغاثة',
    priority_queue: 'قائمة الطوارئ حسب الأولوية',
    map_view: 'الخريطة الميدانية',
    list_view: 'قائمة الحالات',
    sync_now: 'مزامنة الآن',
    offline_badge: 'وضع عدم الاتصال (التخزين المشفر نشط)',
    online_badge: 'متصل بالشبكة',
    triage_score: 'درجة الأولوية',
    immediate_danger: '🚨 خطر فوري على الحياة / إنقاذ عاجل',
    headcount: 'عدد الضحايا',
    needs: 'الاحتياجات',
    landmark: 'المعلم البارز',
    status: 'الحالة',
    action_en_route: '🚚 في الطريق للموقع',
    action_on_scene: '📍 الوصول إلى الموقع',
    action_deliver: '✅ تم تسليم الإغاثة / منجز',
    action_block: '❌ الإبلاغ عن تعذر / عائق',
    reason_required: 'سبب التعذر إلزامي للإبلاغ عن العائق.',
    select_reason: 'اختر سبب التعذر',
    notes_placeholder: 'أدخل ملاحظات ميدانية عن العائق',
    submit_status: 'تأكيد تحديث الحالة',
    back_to_queue: '← العودة للقائمة الرئيسية'
  },
  fr: {
    app_title: 'Intervenant Secours Global',
    priority_queue: 'File des Urgences Prioritaires',
    map_view: 'Carte Tactique',
    list_view: 'Liste des Incidents',
    sync_now: 'Synchroniser',
    offline_badge: 'Mode Hors Ligne (Cache Chiffré Actif)',
    online_badge: 'En Ligne (Sync Directe)',
    triage_score: 'Score de Triage',
    immediate_danger: '🚨 DANGER DE MORT IMMÉDIAT',
    headcount: 'Personnes Concernées',
    needs: 'Besoins',
    landmark: 'Repère',
    status: 'Statut',
    action_en_route: '🚚 En Route vers le Site',
    action_on_scene: '📍 Arrivé sur les Lieux',
    action_deliver: '✅ Secours Livrés / Résolu',
    action_block: '❌ Signaler un Obstacle / Échec',
    reason_required: 'Le motif est obligatoire pour signaler un obstacle.',
    select_reason: 'Sélectionner le Motif',
    notes_placeholder: 'Notes de terrain ou description de l obstacle',
    submit_status: 'ENREGISTRER LE STATUT',
    back_to_queue: '← Retour à la File Prioritaire'
  },
  es: {
    app_title: 'Respondedor de Emergencias Global',
    priority_queue: 'Cola de Prioridad Asignada',
    map_view: 'Mapa Táctico',
    list_view: 'Lista de Incidentes',
    sync_now: 'Sincronizar',
    offline_badge: 'Modo Sin Conexión (Caché Cifrada Activa)',
    online_badge: 'En Línea (Sincronización)',
    triage_score: 'Puntuación de Triaje',
    immediate_danger: '🚨 PELIGRO DE VIDA INMEDIATO',
    headcount: 'Personas Afectadas',
    needs: 'Necesidades',
    landmark: 'Punto de Referencia',
    status: 'Estado',
    action_en_route: '🚚 En Camino al Lugar',
    action_on_scene: '📍 En el Lugar del Incidente',
    action_deliver: '✅ Auxilio Entregado / Resuelto',
    action_block: '❌ Reportar Obstáculo / Bloqueado',
    reason_required: 'El código de motivo es obligatorio para reportar obstáculo.',
    select_reason: 'Seleccionar Código de Motivo',
    notes_placeholder: 'Notas de campo / descripción del obstáculo',
    submit_status: 'ENVIAR ACTUALIZACIÓN DE ESTADO',
    back_to_queue: '← Volver a la Cola de Prioridad'
  }
};

-- AI Medical Review demo schema for Supabase PostgreSQL.
-- Run in Supabase SQL Editor or with: supabase db push

create extension if not exists pgcrypto;

create table if not exists public.medical_patients (
    id uuid primary key default gen_random_uuid(),
    medical_id text not null unique,
    national_id text unique,
    full_name text not null,
    phone text,
    email text,
    street text,
    city text,
    date_of_birth date,
    gender text not null default 'unknown',
    emergency_contact_name text,
    emergency_contact_phone text,
    chronic_diseases text,
    allergies text,
    current_medications text,
    family_history text,
    lifestyle_notes text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint medical_patients_gender_check
        check (gender in ('male', 'female', 'other', 'unknown'))
);

create table if not exists public.medical_health_records (
    id uuid primary key default gen_random_uuid(),
    patient_id uuid not null references public.medical_patients(id) on delete cascade,
    measured_at timestamptz not null,
    heart_rate integer,
    systolic_bp integer,
    diastolic_bp integer,
    temperature numeric(4, 1),
    spo2 numeric(5, 2),
    glucose numeric(6, 2),
    bmi numeric(5, 2),
    raw_note text,
    ai_risk_level text,
    ai_confidence numeric(5, 4),
    ai_label text,
    ai_summary text,
    ai_reason text,
    classified_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint medical_health_records_risk_check
        check (
            ai_risk_level is null
            or ai_risk_level in ('normal', 'need_attention', 'urgent', 'critical')
        ),
    constraint medical_health_records_confidence_check
        check (ai_confidence is null or ai_confidence between 0 and 1),
    constraint medical_health_records_spo2_check
        check (spo2 is null or spo2 between 0 and 100)
);

create table if not exists public.medical_ai_classifications (
    id uuid primary key default gen_random_uuid(),
    patient_id uuid not null references public.medical_patients(id) on delete cascade,
    health_record_id uuid not null unique
        references public.medical_health_records(id) on delete cascade,
    risk_level text not null,
    confidence numeric(5, 4) not null,
    label text,
    summary text,
    reason text,
    classified_at timestamptz not null default now(),
    model_name text,
    model_version text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint medical_ai_classifications_risk_check
        check (risk_level in ('normal', 'need_attention', 'urgent', 'critical')),
    constraint medical_ai_classifications_confidence_check
        check (confidence between 0 and 1)
);

create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

drop trigger if exists set_medical_patients_updated_at on public.medical_patients;
create trigger set_medical_patients_updated_at
before update on public.medical_patients
for each row execute function public.set_updated_at();

drop trigger if exists set_medical_health_records_updated_at on public.medical_health_records;
create trigger set_medical_health_records_updated_at
before update on public.medical_health_records
for each row execute function public.set_updated_at();

drop trigger if exists set_medical_ai_classifications_updated_at on public.medical_ai_classifications;
create trigger set_medical_ai_classifications_updated_at
before update on public.medical_ai_classifications
for each row execute function public.set_updated_at();

create index if not exists medical_patients_full_name_idx
    on public.medical_patients using gin (to_tsvector('simple', full_name));

create index if not exists medical_health_records_patient_measured_idx
    on public.medical_health_records(patient_id, measured_at desc);

create index if not exists medical_health_records_risk_idx
    on public.medical_health_records(ai_risk_level);

create index if not exists medical_ai_classifications_patient_classified_idx
    on public.medical_ai_classifications(patient_id, classified_at desc);

create index if not exists medical_ai_classifications_risk_idx
    on public.medical_ai_classifications(risk_level);

insert into public.medical_patients (
    id,
    medical_id,
    national_id,
    full_name,
    phone,
    email,
    street,
    city,
    date_of_birth,
    gender,
    emergency_contact_name,
    emergency_contact_phone,
    chronic_diseases,
    allergies,
    current_medications,
    family_history,
    lifestyle_notes
) values
(
    '11111111-1111-1111-1111-111111111111',
    'P001',
    '079199900001',
    'Nguyen Van A',
    '0901000001',
    'nguyenvana@example.com',
    '12 Nguyen Trai',
    'Ho Chi Minh City',
    '1968-02-14',
    'male',
    'Nguyen Thi A',
    '0909000001',
    'Hypertension, type 2 diabetes',
    'No known drug allergies',
    'Metformin, Amlodipine',
    'Father had stroke',
    'Low physical activity'
),
(
    '22222222-2222-2222-2222-222222222222',
    'P002',
    '079199900002',
    'Tran Thi B',
    '0901000002',
    'tranthib@example.com',
    '45 Le Loi',
    'Da Nang',
    '1975-07-09',
    'female',
    'Tran Van B',
    '0909000002',
    'Asthma',
    'Penicillin',
    'Salbutamol inhaler',
    'Mother has coronary disease',
    'Occasional shortness of breath'
),
(
    '33333333-3333-3333-3333-333333333333',
    'P003',
    '079199900003',
    'Le Van C',
    '0901000003',
    'levanc@example.com',
    '88 Hai Ba Trung',
    'Ha Noi',
    '1988-11-22',
    'male',
    'Le Thi C',
    '0909000003',
    'None reported',
    'Seafood',
    'None',
    'No major family history',
    'High work stress'
)
on conflict (medical_id) do update set
    national_id = excluded.national_id,
    full_name = excluded.full_name,
    phone = excluded.phone,
    email = excluded.email,
    street = excluded.street,
    city = excluded.city,
    date_of_birth = excluded.date_of_birth,
    gender = excluded.gender,
    emergency_contact_name = excluded.emergency_contact_name,
    emergency_contact_phone = excluded.emergency_contact_phone,
    chronic_diseases = excluded.chronic_diseases,
    allergies = excluded.allergies,
    current_medications = excluded.current_medications,
    family_history = excluded.family_history,
    lifestyle_notes = excluded.lifestyle_notes;

insert into public.medical_health_records (
    id,
    patient_id,
    measured_at,
    heart_rate,
    systolic_bp,
    diastolic_bp,
    temperature,
    spo2,
    glucose,
    bmi,
    raw_note,
    ai_risk_level,
    ai_confidence,
    ai_label,
    ai_summary,
    ai_reason,
    classified_at
) values
(
    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    '11111111-1111-1111-1111-111111111111',
    now() - interval '25 minutes',
    128,
    188,
    112,
    38.4,
    91.2,
    245.0,
    29.4,
    'Chest discomfort, high blood pressure, dizziness.',
    'critical',
    0.9420,
    'Critical cardiovascular risk',
    'Severe hypertension with tachycardia and low oxygen saturation.',
    'BP, heart rate, SpO2, diabetes background, and symptoms indicate immediate review.',
    now() - interval '20 minutes'
),
(
    'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
    '22222222-2222-2222-2222-222222222222',
    now() - interval '45 minutes',
    112,
    156,
    94,
    37.8,
    93.5,
    128.0,
    26.2,
    'Shortness of breath, mild wheezing.',
    'urgent',
    0.8840,
    'Urgent respiratory risk',
    'Asthma background with reduced oxygen saturation and elevated heart rate.',
    'Respiratory symptoms and SpO2 below expected range require fast doctor review.',
    now() - interval '40 minutes'
),
(
    'cccccccc-cccc-cccc-cccc-cccccccccccc',
    '33333333-3333-3333-3333-333333333333',
    now() - interval '2 hours',
    96,
    138,
    88,
    37.1,
    97.6,
    105.0,
    24.8,
    'Fatigue and headache after heavy workload.',
    'need_attention',
    0.7310,
    'Needs monitoring',
    'Mildly elevated blood pressure and stress symptoms.',
    'No immediate danger signs, but follow-up is recommended.',
    now() - interval '110 minutes'
)
on conflict (id) do update set
    patient_id = excluded.patient_id,
    measured_at = excluded.measured_at,
    heart_rate = excluded.heart_rate,
    systolic_bp = excluded.systolic_bp,
    diastolic_bp = excluded.diastolic_bp,
    temperature = excluded.temperature,
    spo2 = excluded.spo2,
    glucose = excluded.glucose,
    bmi = excluded.bmi,
    raw_note = excluded.raw_note,
    ai_risk_level = excluded.ai_risk_level,
    ai_confidence = excluded.ai_confidence,
    ai_label = excluded.ai_label,
    ai_summary = excluded.ai_summary,
    ai_reason = excluded.ai_reason,
    classified_at = excluded.classified_at;

insert into public.medical_ai_classifications (
    id,
    patient_id,
    health_record_id,
    risk_level,
    confidence,
    label,
    summary,
    reason,
    classified_at,
    model_name,
    model_version
) values
(
    'dddddddd-dddd-dddd-dddd-dddddddddddd',
    '11111111-1111-1111-1111-111111111111',
    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    'critical',
    0.9420,
    'Critical cardiovascular risk',
    'Severe hypertension with tachycardia and low oxygen saturation.',
    'BP, heart rate, SpO2, diabetes background, and symptoms indicate immediate review.',
    now() - interval '20 minutes',
    'medical-triage-ai',
    'demo-v1'
),
(
    'eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee',
    '22222222-2222-2222-2222-222222222222',
    'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
    'urgent',
    0.8840,
    'Urgent respiratory risk',
    'Asthma background with reduced oxygen saturation and elevated heart rate.',
    'Respiratory symptoms and SpO2 below expected range require fast doctor review.',
    now() - interval '40 minutes',
    'medical-triage-ai',
    'demo-v1'
),
(
    'ffffffff-ffff-ffff-ffff-ffffffffffff',
    '33333333-3333-3333-3333-333333333333',
    'cccccccc-cccc-cccc-cccc-cccccccccccc',
    'need_attention',
    0.7310,
    'Needs monitoring',
    'Mildly elevated blood pressure and stress symptoms.',
    'No immediate danger signs, but follow-up is recommended.',
    now() - interval '110 minutes',
    'medical-triage-ai',
    'demo-v1'
)
on conflict (health_record_id) do update set
    patient_id = excluded.patient_id,
    risk_level = excluded.risk_level,
    confidence = excluded.confidence,
    label = excluded.label,
    summary = excluded.summary,
    reason = excluded.reason,
    classified_at = excluded.classified_at,
    model_name = excluded.model_name,
    model_version = excluded.model_version;

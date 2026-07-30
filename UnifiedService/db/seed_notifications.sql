-- Demo notifications for the current mobile test user.
-- Re-running this script replaces only notifications created by this seed.
-- Run on Supabase SQL Editor or with a PostgreSQL client.

BEGIN;

DELETE FROM notifications
WHERE user_id = 'fb98c1d3-ae8c-42bc-b328-68fa893f80f3'::uuid
  AND source = 'demo_seed_notifications';

INSERT INTO notifications (
    user_id,
    type,
    title,
    body,
    severity,
    source,
    metadata,
    read_at,
    created_at
)
SELECT
    'fb98c1d3-ae8c-42bc-b328-68fa893f80f3'::uuid,
    seeded.type,
    seeded.title,
    seeded.body,
    seeded.severity,
    'demo_seed_notifications',
    seeded.metadata,
    seeded.read_at,
    seeded.created_at
FROM (
    VALUES
        (
            'protocol_check',
            'Tiến độ theo dõi huyết áp',
            'Bạn đã hoàn thành 6/7 ngày đo đủ sáng và tối. Cần thêm 1 ngày để hoàn chỉnh bảng theo dõi tuần.',
            'info',
            '{"requiredDays":7,"completedDays":6,"missingDays":1,"morningDays":7,"eveningDays":6,"totalDays":7,"isComplete":false}'::jsonb,
            NULL::timestamptz,
            NOW() - INTERVAL '10 minutes'
        ),
        (
            'doctor_review',
            'Bác sĩ đã xem xét báo cáo',
            'BS. Nguyễn Minh Anh đã hoàn tất đánh giá báo cáo tuần của bạn. Các chỉ số hiện tại cần tiếp tục được theo dõi tại nhà.',
            'success',
            '{"state":"reviewed","doctorDecision":"continue_monitoring","finalRiskLevel":"medium","reviewNote":"Tiếp tục đo huyết áp sáng và tối trong 7 ngày.","reviewedByName":"BS. Nguyễn Minh Anh","reviewedAt":"2026-07-27T08:30:00+07:00","isReferred":false}'::jsonb,
            NULL::timestamptz,
            NOW() - INTERVAL '35 minutes'
        ),
        (
            'protocol_check',
            'Tiến độ theo dõi huyết áp',
            'Bạn đã hoàn thành 5/7 ngày đo đủ sáng và tối. Cần thêm 2 ngày để hoàn chỉnh bảng theo dõi tuần.',
            'info',
            '{"requiredDays":7,"completedDays":5,"missingDays":2,"morningDays":6,"eveningDays":5,"totalDays":6,"isComplete":false}'::jsonb,
            NULL::timestamptz,
            NOW() - INTERVAL '2 hours'
        ),
        (
            'doctor_review',
            'Bác sĩ đề nghị khám chuyên khoa',
            'BS. Trần Thu Hà đề nghị bạn khám chuyên khoa Tim mạch để được đánh giá thêm và điều chỉnh kế hoạch theo dõi.',
            'warning',
            '{"state":"referred","doctorDecision":"refer","finalRiskLevel":"high","reviewNote":"Mang theo nhật ký huyết áp 7 ngày khi đi khám.","reviewedByName":"BS. Trần Thu Hà","reviewedAt":"2026-07-26T16:15:00+07:00","isReferred":true,"referralDepartment":"Tim mạch","referralReason":"Huyết áp tại nhà còn cao qua nhiều lần đo"}'::jsonb,
            NULL::timestamptz,
            NOW() - INTERVAL '5 hours'
        ),
        (
            'protocol_check',
            'Cần đo đủ sáng và tối',
            'Bạn đã hoàn thành 3/7 ngày đo đủ sáng và tối. Hãy duy trì đo hai buổi mỗi ngày.',
            'warning',
            '{"requiredDays":7,"completedDays":3,"missingDays":4,"morningDays":4,"eveningDays":3,"totalDays":4,"isComplete":false}'::jsonb,
            NOW() - INTERVAL '20 hours',
            NOW() - INTERVAL '1 day'
        ),
        (
            'doctor_review',
            'Bác sĩ đã phản hồi báo cáo',
            'BS. Lê Hoàng Nam ghi nhận huyết áp đang cải thiện. Bạn nên tiếp tục dùng thuốc và theo dõi theo hướng dẫn hiện tại.',
            'success',
            '{"state":"reviewed","doctorDecision":"maintain_treatment","finalRiskLevel":"low","reviewNote":"Tiếp tục kế hoạch hiện tại và tái khám đúng hẹn.","reviewedByName":"BS. Lê Hoàng Nam","reviewedAt":"2026-07-25T09:00:00+07:00","isReferred":false}'::jsonb,
            NOW() - INTERVAL '36 hours',
            NOW() - INTERVAL '2 days'
        ),
        (
            'protocol_check',
            'Tiến độ theo dõi huyết áp',
            'Bạn đã hoàn thành 2/7 ngày đo đủ sáng và tối. Cần thêm 5 ngày để hoàn chỉnh bảng theo dõi tuần.',
            'info',
            '{"requiredDays":7,"completedDays":2,"missingDays":5,"morningDays":3,"eveningDays":2,"totalDays":3,"isComplete":false}'::jsonb,
            NOW() - INTERVAL '60 hours',
            NOW() - INTERVAL '3 days'
        ),
        (
            'doctor_review',
            'Bác sĩ cập nhật kế hoạch điều trị',
            'BS.CKI Phạm Quang Huy đã xem lại diễn biến huyết áp và đề nghị điều chỉnh kế hoạch điều trị, đồng thời theo dõi sát trong tuần tới.',
            'warning',
            '{"state":"reviewed","doctorDecision":"adjust_treatment","finalRiskLevel":"high","reviewNote":"Huyết áp buổi sáng còn cao trên nhiều ngày. Dùng thuốc đúng theo đơn mới, tiếp tục ghi nhận huyết áp hai lần mỗi ngày và liên hệ cơ sở y tế nếu có chóng mặt, đau ngực hoặc khó thở.","reviewedByName":"BS.CKI Phạm Quang Huy","reviewedAt":"2026-07-23T14:20:00+07:00","isReferred":false}'::jsonb,
            NOW() - INTERVAL '84 hours',
            NOW() - INTERVAL '4 days'
        ),
        (
            'protocol_check',
            'Đã đủ dữ liệu theo dõi tuần',
            'Bạn đã có đủ 7 ngày đo sáng và tối. Báo cáo tuần hiện đã đủ dữ liệu để bác sĩ xem xét.',
            'success',
            '{"requiredDays":7,"completedDays":7,"missingDays":0,"morningDays":7,"eveningDays":7,"totalDays":7,"isComplete":true}'::jsonb,
            NOW() - INTERVAL '108 hours',
            NOW() - INTERVAL '5 days'
        ),
        (
            'doctor_review',
            'Bác sĩ hẹn tái khám',
            'ThS.BS. Đỗ Ngọc Lan đã xem xét báo cáo và đề nghị bạn tái khám theo lịch để đánh giá đáp ứng điều trị.',
            'info',
            '{"state":"reviewed","doctorDecision":"follow_up","finalRiskLevel":"medium","reviewNote":"Đặt lịch tái khám trong vòng 2 tuần. Vui lòng mang theo máy đo huyết áp cá nhân, danh sách thuốc đang dùng và nhật ký đo gần nhất.","reviewedByName":"ThS.BS. Đỗ Ngọc Lan","reviewedAt":"2026-07-21T10:45:00+07:00","isReferred":false}'::jsonb,
            NOW() - INTERVAL '132 hours',
            NOW() - INTERVAL '6 days'
        )
) AS seeded(type, title, body, severity, metadata, read_at, created_at)
WHERE EXISTS (
    SELECT 1
    FROM users
    WHERE id = 'fb98c1d3-ae8c-42bc-b328-68fa893f80f3'::uuid
);

COMMIT;

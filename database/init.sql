-- Docker 초기화 스크립트
-- 이 파일은 Docker 컨테이너 최초 실행 시 자동으로 실행됩니다.

-- ETL 사용자에게 권한 부여
GRANT ALL PRIVILEGES ON engagement_dw.* TO 'etl_user'@'%';
FLUSH PRIVILEGES;

-- 데이터베이스 확인
SELECT 'Database engagement_dw initialized successfully' AS status;

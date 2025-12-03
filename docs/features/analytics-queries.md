# 분석 쿼리

데이터 웨어하우스에서 마케팅 인사이트를 추출하기 위한 SQL 쿼리 모음입니다.

## 임원급 리드 타겟팅

특정 토픽에 관심있는 임원급 리드를 식별합니다.

```sql
SELECT DISTINCT
    l.lead_id, l.email, l.company, l.job_title, l.jobtitle_seniority,
    COUNT(e.event_id) as content_views
FROM leads l
JOIN engagement_events e ON l.lead_id = e.lead_id
JOIN contents c ON e.content_id = c.content_id
WHERE e.event_type = 'page_view'
  AND (c.topic LIKE '%AI%' OR JSON_CONTAINS(c.tags, '"AI"'))
  AND l.jobtitle_seniority IN ('C-Level', 'VP', 'Director')
GROUP BY l.lead_id
ORDER BY content_views DESC;
```

## 이탈 위험 리드 식별

최근 활동이 급감한 리드를 식별합니다.

```sql
WITH last_month AS (
    SELECT e.lead_id, COUNT(*) as views
    FROM engagement_events e
    JOIN contents c ON e.content_id = c.content_id
    WHERE e.event_type = 'page_view'
      AND c.funnel_stage IN ('MOFU', 'BOFU')
      AND e.event_timestamp >= DATE_SUB(CURDATE(), INTERVAL 2 MONTH)
      AND e.event_timestamp < DATE_SUB(CURDATE(), INTERVAL 1 MONTH)
    GROUP BY e.lead_id
    HAVING COUNT(*) >= 3
),
this_month AS (
    SELECT e.lead_id, COUNT(*) as views
    FROM engagement_events e
    JOIN contents c ON e.content_id = c.content_id
    WHERE e.event_type = 'page_view'
      AND c.funnel_stage IN ('MOFU', 'BOFU')
      AND e.event_timestamp >= DATE_SUB(CURDATE(), INTERVAL 1 MONTH)
    GROUP BY e.lead_id
)
SELECT l.email, l.company, lm.views as last_month, COALESCE(tm.views, 0) as this_month,
       ROUND((lm.views - COALESCE(tm.views, 0)) / lm.views * 100, 1) as drop_pct
FROM last_month lm
JOIN leads l ON lm.lead_id = l.lead_id
LEFT JOIN this_month tm ON lm.lead_id = tm.lead_id
WHERE (lm.views - COALESCE(tm.views, 0)) / lm.views >= 0.8
ORDER BY drop_pct DESC;
```

## 리드 인사이트 뷰

리드별 주요 관심사와 활동 요약을 제공하는 뷰입니다.

```sql
CREATE OR REPLACE VIEW lead_insights AS
SELECT
    l.lead_id, l.email, l.company, l.job_title, l.jobtitle_seniority,
    (SELECT c.topic FROM engagement_events e JOIN contents c ON e.content_id = c.content_id
     WHERE e.lead_id = l.lead_id AND e.event_type = 'page_view' AND c.topic IS NOT NULL
     GROUP BY c.topic ORDER BY COUNT(*) DESC LIMIT 1) as top_interest,
    (SELECT COUNT(*) FROM engagement_events e
     WHERE e.lead_id = l.lead_id AND e.event_type = 'page_view') as total_page_views,
    (SELECT MAX(event_timestamp) FROM engagement_events e
     WHERE e.lead_id = l.lead_id) as last_activity
FROM leads l;
```

## 유입 채널별 분석 (UTM)

### 채널별 페이지뷰

```sql
SELECT
    utm_source,
    utm_medium,
    COUNT(*) as page_views,
    COUNT(DISTINCT lead_id) as unique_visitors
FROM engagement_events
WHERE event_type = 'page_view'
  AND utm_source IS NOT NULL
GROUP BY utm_source, utm_medium
ORDER BY page_views DESC;
```

### 캠페인별 전환율

```sql
WITH campaign_visits AS (
    SELECT DISTINCT lead_id, utm_campaign
    FROM engagement_events
    WHERE utm_campaign IS NOT NULL
),
form_submits AS (
    SELECT DISTINCT lead_id
    FROM engagement_events
    WHERE event_type = 'form_submit'
)
SELECT
    cv.utm_campaign,
    COUNT(cv.lead_id) as visitors,
    COUNT(fs.lead_id) as conversions,
    ROUND(COUNT(fs.lead_id) * 100.0 / COUNT(cv.lead_id), 2) as conversion_rate
FROM campaign_visits cv
LEFT JOIN form_submits fs ON cv.lead_id = fs.lead_id
GROUP BY cv.utm_campaign
ORDER BY conversions DESC;
```

## Deal 분석

### Pipeline별 Deal 현황

```sql
SELECT
    pipeline_id,
    deal_stage,
    COUNT(*) as deal_count,
    SUM(amount) as total_amount,
    AVG(amount) as avg_amount
FROM deals
WHERE is_closed = FALSE
GROUP BY pipeline_id, deal_stage
ORDER BY pipeline_id, deal_count DESC;
```

### 판매가능성별 Deal 분포

```sql
SELECT
    JSON_UNQUOTE(JSON_EXTRACT(properties, '$.confirmation_of_sales_secured')) as win_probability,
    COUNT(*) as deal_count,
    SUM(amount) as total_amount
FROM deals
WHERE properties IS NOT NULL
  AND JSON_EXTRACT(properties, '$.confirmation_of_sales_secured') IS NOT NULL
GROUP BY win_probability
ORDER BY deal_count DESC;
```

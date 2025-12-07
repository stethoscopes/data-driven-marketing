"""
MariaDB engagement_events (page_view) -> Neo4j VIEWED 관계 동기화 스크립트

Usage:
    python -m src.engagement_etl.sync_viewed_to_neo4j [--batch-size 10000] [--clear]
"""

import os
import argparse
from datetime import datetime
import mariadb
from neo4j import GraphDatabase

# MariaDB 설정
MARIADB_CONFIG = {
    'host': os.getenv('MARIADB_HOST', '127.0.0.1'),
    'port': int(os.getenv('MARIADB_PORT', 3306)),
    'user': os.getenv('MARIADB_USER', 'root'),
    'password': os.getenv('MARIADB_PASSWORD', 'rootpassword'),
    'database': os.getenv('MARIADB_DATABASE', 'engagement_dw')
}

# Neo4j 설정
NEO4J_URI = os.getenv('NEO4J_URI', 'bolt://localhost:7687')
NEO4J_USER = os.getenv('NEO4J_USER', 'neo4j')
NEO4J_PASSWORD = os.getenv('NEO4J_PASSWORD', 'your_secure_password_here')


def get_mariadb_connection():
    """MariaDB 연결"""
    return mariadb.connect(**MARIADB_CONFIG)


def get_neo4j_driver():
    """Neo4j 드라이버"""
    return GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))


def clear_viewed_relationships(neo4j_driver):
    """기존 VIEWED 관계 모두 삭제"""
    with neo4j_driver.session() as session:
        result = session.run("MATCH ()-[v:VIEWED]->() DELETE v RETURN count(v) as deleted")
        deleted = result.single()["deleted"]
        print(f"Deleted {deleted} existing VIEWED relationships")


def get_total_page_views(mariadb_conn):
    """전체 page_view 이벤트 수 조회"""
    cursor = mariadb_conn.cursor()
    cursor.execute("""
        SELECT COUNT(*) FROM engagement_events
        WHERE event_type = 'page_view' AND content_id IS NOT NULL
    """)
    total = cursor.fetchone()[0]
    cursor.close()
    return total


def fetch_page_views_batch(mariadb_conn, offset, batch_size):
    """page_view 이벤트 배치 조회"""
    cursor = mariadb_conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT
            event_id,
            lead_id,
            content_id,
            event_timestamp
        FROM engagement_events
        WHERE event_type = 'page_view'
          AND content_id IS NOT NULL
          AND lead_id IS NOT NULL
        ORDER BY event_id
        LIMIT %s OFFSET %s
    """, (batch_size, offset))
    rows = cursor.fetchall()
    cursor.close()
    return rows


def sync_viewed_batch(neo4j_driver, events):
    """VIEWED 관계 배치 생성"""
    with neo4j_driver.session() as session:
        # UNWIND를 사용한 배치 처리
        query = """
        UNWIND $events AS event
        MATCH (l:Lead {lead_id: event.lead_id})
        MATCH (c:Content {content_id: event.content_id})
        MERGE (l)-[v:VIEWED {event_id: event.event_id}]->(c)
        SET v.timestamp = event.timestamp
        RETURN count(v) as created
        """

        # 이벤트 데이터 변환
        event_data = []
        for e in events:
            event_data.append({
                'event_id': str(e['event_id']),
                'lead_id': str(e['lead_id']),
                'content_id': str(e['content_id']),
                'timestamp': e['event_timestamp'].isoformat() if e['event_timestamp'] else None
            })

        result = session.run(query, events=event_data)
        return result.single()["created"]


def main():
    parser = argparse.ArgumentParser(description='Sync page_view events to Neo4j VIEWED relationships')
    parser.add_argument('--batch-size', type=int, default=10000, help='Batch size for processing')
    parser.add_argument('--clear', action='store_true', help='Clear existing VIEWED relationships first')
    args = parser.parse_args()

    print(f"Starting sync at {datetime.now()}")
    print(f"Batch size: {args.batch_size}")

    # 연결
    mariadb_conn = get_mariadb_connection()
    neo4j_driver = get_neo4j_driver()

    try:
        # 기존 관계 삭제 (옵션)
        if args.clear:
            print("Clearing existing VIEWED relationships...")
            clear_viewed_relationships(neo4j_driver)

        # 전체 건수 확인
        total = get_total_page_views(mariadb_conn)
        print(f"Total page_view events to sync: {total:,}")

        # 배치 처리
        offset = 0
        total_synced = 0
        batch_num = 0

        while offset < total:
            batch_num += 1
            events = fetch_page_views_batch(mariadb_conn, offset, args.batch_size)

            if not events:
                break

            synced = sync_viewed_batch(neo4j_driver, events)
            total_synced += synced
            offset += len(events)

            progress = (offset / total) * 100
            print(f"Batch {batch_num}: Synced {synced:,} | Total: {total_synced:,} / {total:,} ({progress:.1f}%)")

        print(f"\nSync completed at {datetime.now()}")
        print(f"Total synced: {total_synced:,}")

    finally:
        mariadb_conn.close()
        neo4j_driver.close()


if __name__ == '__main__':
    main()

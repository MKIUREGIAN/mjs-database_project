USE optworkbench;

DROP PROCEDURE IF EXISTS seed_events;
DELIMITER //

CREATE PROCEDURE seed_events()
BEGIN
    DECLARE i BIGINT UNSIGNED DEFAULT 0;
    DECLARE r VARCHAR(10);
    DECLARE t DATETIME(3);
    DECLARE v DECIMAL(12,2);
    DECLARE c VARCHAR(20);

    SET i = 0;
    WHILE i < 500000 DO
        -- skewed region distribution
        IF i < 450000 THEN SET r = 'EU';
        ELSEIF i < 475000 THEN SET r = 'US';
        ELSE SET r = 'APAC';
        END IF;

        -- timestamp spread over 2 years
        SET t = DATE_ADD('2024-01-01', INTERVAL FLOOR(RAND() * 730) DAY)
              + INTERVAL FLOOR(RAND() * 86400) SECOND;

        SET v = ROUND(RAND() * 10000, 2);

        -- categories with some skew too
        IF i < 200000 THEN SET c = 'clicks';
        ELSEIF i < 400000 THEN SET c = 'views';
        ELSE SET c = 'purchases';
        END IF;

        INSERT INTO events (region, ts, value, category) VALUES (r, t, v, c);
        SET i = i + 1;
    END WHILE;
END //

DELIMITER ;

CALL seed_events();
DROP PROCEDURE seed_events;

DROP PROCEDURE IF EXISTS seed_tags;
DELIMITER //

CREATE PROCEDURE seed_tags()
BEGIN
    DECLARE i BIGINT UNSIGNED DEFAULT 0;
    DECLARE eid BIGINT UNSIGNED;
    DECLARE t VARCHAR(30);
    DECLARE w DECIMAL(6,2);
    DECLARE tag_pool VARCHAR(100) DEFAULT 'alpha,beta,gamma,delta,epsilon,zeta,eta,theta';

    SET i = 0;
    WHILE i < 2000000 DO
        SET eid = FLOOR(1 + RAND() * 500000);
        SET t = SUBSTRING_INDEX(SUBSTRING_INDEX(tag_pool, ',', FLOOR(1 + RAND() * 8)), ',', -1);
        SET w = ROUND(RAND() * 100, 2);

        INSERT INTO event_tags (event_id, tag, weight) VALUES (eid, t, w);
        SET i = i + 1;
    END WHILE;
END //

DELIMITER ;

CALL seed_tags();
DROP PROCEDURE seed_tags;

DROP PROCEDURE IF EXISTS seed_summary;
DELIMITER //

CREATE PROCEDURE seed_summary()
BEGIN
    DECLARE d DATE DEFAULT '2024-01-01';
    DECLARE r VARCHAR(10);
    DECLARE cnt BIGINT UNSIGNED;
    DECLARE total_val DECIMAL(20,2);
    DECLARE days INT DEFAULT 0;

    WHILE days < 1000 DO
        SET r = 'EU';
        WHILE r != '' DO
            SELECT COUNT(*), SUM(value) INTO cnt, total_val
            FROM events
            WHERE DATE(ts) = d AND region = r;

            INSERT INTO daily_summary (event_date, region, cnt, total_val)
            VALUES (d, r, cnt, total_val);

            CASE r
                WHEN 'EU' THEN SET r = 'US';
                WHEN 'US' THEN SET r = 'APAC';
                ELSE SET r = '';
            END CASE;
        END WHILE;
        SET d = DATE_ADD(d, INTERVAL 1 DAY);
        SET days = days + 1;
    END WHILE;
END //

DELIMITER ;

CALL seed_summary();
DROP PROCEDURE seed_summary;

ANALYZE TABLE events;
ANALYZE TABLE event_tags;
ANALYZE TABLE daily_summary;

SELECT 'events' AS tbl, COUNT(*) AS rows FROM events
UNION ALL SELECT 'event_tags', COUNT(*) FROM event_tags
UNION ALL SELECT 'daily_summary', COUNT(*) FROM daily_summary;

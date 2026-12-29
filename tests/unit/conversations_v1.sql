BEGIN TRANSACTION;
CREATE TABLE conversation (
        user TEXT NOT NULL,
        id TEXT NOT NULL,
        agent TEXT NOT NULL,
        title TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        revision INTEGER NOT NULL,
        content TEXT NOT NULL,
        PRIMARY KEY (user, id)
    );
INSERT INTO "conversation" VALUES('ann','3c708993-1e9f-4f80-a8d0-b4de8b539572','','Refund order 1042','2026-12-28T15:18:26.289683+00:00','2026-12-28T15:18:26.293163+00:00',2,'{"messages":[{"id":"59b1013d-c810-4568-9c90-52894df83292","role":"user","content":"Refund order 1042"},{"id":"f85d3cc5-240f-4368-8690-90db4eace9e9","role":"reasoning","content":"Look it up."},{"id":"7c23e566-8507-4ca1-8439-08cbb682ef2b","role":"assistant","toolCalls":[{"id":"7c23e566-8507-4ca1-8439-08cbb682ef2b","type":"function","function":{"name":"count_orders","arguments":"{\"status\": \"late\"}"}}]},{"id":"a8ed2d37-3d51-49a4-b527-31b1be009450","role":"tool","content":"7","toolCallId":"7c23e566-8507-4ca1-8439-08cbb682ef2b"},{"id":"be96d402-a5c4-4835-9d65-9c545565a8a0","role":"assistant","content":"Seven orders."},{"id":"1437ac85-b488-4109-8f87-3cd1206a78b9","role":"assistant","toolCalls":[{"id":"1437ac85-b488-4109-8f87-3cd1206a78b9","type":"function","function":{"name":"refund_order","arguments":"{\"id\": 1042}"}}]}],"state":{"orders":7},"items":[{"kind":"message","id":"59b1013d-c810-4568-9c90-52894df83292","name":"","data":null,"role":"user","text":"Refund order 1042","done":true,"rating":null},{"kind":"reasoning","id":"reasoning-f85d3cc5-240f-4368-8690-90db4eace9e9","name":"","data":null,"text":"Look it up.","done":true,"seconds":0.0008739579934626818},{"kind":"tool","id":"7c23e566-8507-4ca1-8439-08cbb682ef2b","name":"count_orders","data":7,"arguments":{"status":"late"},"status":"done","text":"7"},{"kind":"message","id":"be96d402-a5c4-4835-9d65-9c545565a8a0","name":"","data":null,"role":"assistant","text":"Seven orders.","done":true,"rating":null},{"kind":"tool","id":"1437ac85-b488-4109-8f87-3cd1206a78b9","name":"refund_order","data":null,"arguments":{"id":1042},"status":"waiting","text":""},{"kind":"approval","id":"int-1437ac85-b488-4109-8f87-3cd1206a78b9","name":"refund_order","data":null,"message":"Approve refund_order?","arguments":{"id":1042},"status":"open"}],"interrupts":{"int-1437ac85-b488-4109-8f87-3cd1206a78b9":{"id":"int-1437ac85-b488-4109-8f87-3cd1206a78b9","reason":"tool_call","message":"Approve refund_order?","toolCallId":"1437ac85-b488-4109-8f87-3cd1206a78b9"}},"calls":{},"answers":{},"resume":[],"sent":1,"thoughts":{"f85d3cc5-240f-4368-8690-90db4eace9e9":"reasoning-f85d3cc5-240f-4368-8690-90db4eace9e9"},"is_running":false}');
CREATE INDEX conversation_by_time ON conversation (user, updated_at);
COMMIT;
PRAGMA user_version = 1;

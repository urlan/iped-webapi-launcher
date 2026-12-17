import com.sun.net.httpserver.HttpServer;

import java.io.File;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Test double of iped-webapi.jar: same arguments, same messages for the
 * errors the launcher detects, and GET /sources with the same JSON shape.
 */
public class FakeWebApi {

    public static void main(String[] args) throws Exception {
        String host = "0.0.0.0";
        int port = 8080;
        String sources = null;
        for (String arg : args) {
            if (arg.startsWith("--host=")) host = arg.substring(7);
            else if (arg.startsWith("--port=")) port = Integer.parseInt(arg.substring(7));
            else if (arg.startsWith("--sources=")) sources = arg.substring(10);
        }
        if (sources == null) {
            System.err.println("missing --sources option");
            System.exit(-1);
        }
        String json = new String(Files.readAllBytes(new File(sources).toPath()), StandardCharsets.UTF_8);
        Map<String, String> cases = parse(json);
        for (Map.Entry<String, String> entry : cases.entrySet()) {
            System.out.println("Loading case " + entry.getKey());
            File index = new File(new File(entry.getValue(), "iped"), "index");
            if (!index.exists()) {
                throw new RuntimeException("Index not found: " + index.getAbsolutePath());
            }
            if (new File(index, "TOO_OLD").exists()) {
                throw new RuntimeException(
                        "org.apache.lucene.index.IndexFormatTooOldException: Format version is not supported");
            }
        }
        HttpServer server = HttpServer.create(new InetSocketAddress(host, port), 0);
        StringBuilder body = new StringBuilder("{\"data\":[");
        int i = 0;
        for (Map.Entry<String, String> entry : cases.entrySet()) {
            if (i++ > 0) body.append(',');
            body.append("{\"id\":\"").append(entry.getKey()).append("\",\"path\":\"")
                    .append(entry.getValue().replace("\\", "\\\\")).append("\"}");
        }
        body.append("]}");
        byte[] bytes = body.toString().getBytes(StandardCharsets.UTF_8);
        server.createContext("/sources", exchange -> {
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(200, bytes.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(bytes);
            }
        });
        server.start();
        System.out.println(String.format("Jersey app started with WADL available at %nhttp://%s:%d/application.wadl%n",
                host, port));
    }

    private static Map<String, String> parse(String json) {
        Map<String, String> result = new LinkedHashMap<>();
        Matcher m = Pattern.compile("\\{[^}]*\\}").matcher(json);
        while (m.find()) {
            String obj = m.group();
            String id = field(obj, "id");
            if (result.containsKey(id)) {
                throw new RuntimeException("duplicated id: " + id);
            }
            result.put(id, field(obj, "path").replace("\\\\", "\\"));
        }
        return result;
    }

    private static String field(String obj, String name) {
        Matcher m = Pattern.compile("\"" + name + "\"\\s*:\\s*\"((?:[^\"\\\\]|\\\\.)*)\"").matcher(obj);
        return m.find() ? m.group(1) : "";
    }
}

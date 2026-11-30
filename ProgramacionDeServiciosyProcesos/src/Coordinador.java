import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

// Proceso padre: lanza Validador, Analizador y GeneradorInformacionTaller uno detrás de otro
// y les pasa los datos por stdin. Códigos de salida: 0 bien, 10 pedido rechazado, 20 timeout, 30 otro fallo
public class Coordinador {

    // Tiempo máximo que puede tardar cada hijo
    static final int TIMEOUT_SEGUNDOS = 10;

    // Resultado del último hijo ejecutado
    static int codigo;
    static String salida;
    static boolean timeout;

    public static void main(String[] args) throws IOException, InterruptedException {

        System.setOut(new PrintStream(System.out, true, StandardCharsets.UTF_8));

        String fichero = "datos/ficha_fabricacion.csv";
        String opcion = "";

        // --bloquear sirve para probar el timeout; cualquier otro argumento es el CSV a procesar
        for (String arg : args) {
            if (arg.equals("--bloquear")) {
                opcion = "--bloquear";
            } else {
                fichero = arg;
            }
        }

        Files.createDirectories(Path.of("salida"));
        log("Coordinador: inicio con el fichero " + fichero);

        // Si no existe el fichero no se lanza nada
        if (!Files.exists(Path.of(fichero))) {
            System.out.println("ERROR: no existe el fichero " + fichero);
            log("Coordinador: no existe el fichero, fin con código 30");
            System.exit(30);
        }

        List<String> lineas = Files.readAllLines(Path.of(fichero), StandardCharsets.UTF_8);

        // 1. Validador: comprueba que el CSV está bien
        System.out.println("1. VALIDADOR");
        ejecutar("Validador", lineas, opcion);
        System.out.println(salida);

        // El hijo se ha pasado de tiempo y lo hemos matado
        if (timeout) {
            log("Coordinador: cancelado por timeout, fin con código 20");
            System.exit(20);
        }
        // El Validador ha encontrado errores en el pedido
        if (codigo != 0) {
            log("Coordinador: pedido rechazado, fin con código 10");
            System.exit(10);
        }

        // 2. Analizador: le pasamos el CSV con "pedido válido" delante para que sepa que ya está validado
        System.out.println("2. ANALIZADOR");
        List<String> pedidoValidado = new ArrayList<>();
        pedidoValidado.add("pedido válido");
        pedidoValidado.addAll(lineas);

        ejecutar("Analizador", pedidoValidado, "");
        System.out.println(salida);
        if (codigo != 0) {
            log("Coordinador: fallo del Analizador, fin con código 30");
            System.exit(30);
        }
        Files.writeString(Path.of("salida/resumen_pedido.txt"), salida, StandardCharsets.UTF_8);

        // 3. Generador: recibe por stdin lo que ha sacado el Analizador
        System.out.println("3. GENERADOR DE FICHAS");
        ejecutar("GeneradorInformacionTaller", List.of(salida.split("\n")), "");
        System.out.println(salida);
        if (codigo != 0) {
            log("Coordinador: fallo del Generador, fin con código 30");
            System.exit(30);
        }
        Files.writeString(Path.of("salida/fichas_taller.txt"), salida, StandardCharsets.UTF_8);

        log("Coordinador: todo correcto, fin con código 0");
        System.exit(0);
    }

    // Lanza un hijo, le escribe las líneas por su stdin, espera como mucho 10 s y lee su stdout.
    // Deja el resultado en codigo, salida y timeout
    static void ejecutar(String clase, List<String> lineas, String opcion)
            throws IOException, InterruptedException {

        // Se lanza otra JVM con el mismo java y el mismo classpath que el padre
        String java = System.getProperty("java.home") + "/bin/java";
        String classpath = System.getProperty("java.class.path");

        ProcessBuilder constructor;
        if (opcion.isEmpty()) {
            constructor = new ProcessBuilder(java, "-cp", classpath, clase);
        } else {
            constructor = new ProcessBuilder(java, "-cp", classpath, clase, opcion);
        }
        // Junta el stderr del hijo con su stdout para leerlo todo junto
        constructor.redirectErrorStream(true);

        long inicio = System.currentTimeMillis();
        // Aquí se crea el proceso hijo
        Process proceso = constructor.start();

        // stdin del hijo: lo que escribimos aquí lo lee el hijo con System.in
        BufferedWriter escritor = new BufferedWriter(
                new OutputStreamWriter(proceso.getOutputStream(), StandardCharsets.UTF_8));
        for (String linea : lineas) {
            escritor.write(linea);
            escritor.newLine();
        }
        // Al cerrar, el hijo recibe el fin de los datos (si no, se quedaría esperando)
        escritor.close();

        // Espera a que termine, pero como mucho TIMEOUT_SEGUNDOS
        boolean haTerminado = proceso.waitFor(TIMEOUT_SEGUNDOS, TimeUnit.SECONDS);
        long tiempo = System.currentTimeMillis() - inicio;

        // No ha terminado a tiempo: se mata el proceso
        if (!haTerminado) {
            proceso.destroyForcibly();
            timeout = true;
            codigo = -1;
            salida = "ERROR: " + clase + " no ha terminado en " + TIMEOUT_SEGUNDOS + " segundos y se ha detenido";
            log(clase + ": TIMEOUT | PID " + proceso.pid() + " | " + tiempo + " ms | proceso detenido");
            return;
        }

        // stdout del hijo: aquí leemos lo que el hijo ha escrito con System.out
        BufferedReader lector = new BufferedReader(
                new InputStreamReader(proceso.getInputStream(), StandardCharsets.UTF_8));
        StringBuilder texto = new StringBuilder();
        String linea;
        while ((linea = lector.readLine()) != null) {
            texto.append(linea).append("\n");
        }
        lector.close();

        timeout = false;
        // Código con el que ha terminado el hijo (System.exit)
        codigo = proceso.exitValue();
        salida = texto.toString().trim();
        log(clase + ": PID " + proceso.pid() + " | código " + codigo + " | " + tiempo + " ms");
    }

    // Añade una línea con fecha y hora al final de salida/procesamiento.log
    static void log(String mensaje) throws IOException {
        String linea = LocalDateTime.now().withNano(0) + " | " + mensaje + "\n";
        Files.writeString(Path.of("salida/procesamiento.log"), linea, StandardCharsets.UTF_8,
                StandardOpenOption.CREATE, StandardOpenOption.APPEND);
    }
}
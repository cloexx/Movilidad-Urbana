// ==========================================================
// PROYECTO PUNO - MOVILIDAD URBANA
// Componente de algoritmos y estructuras de datos
// ==========================================================

#include <algorithm>
#include <cmath>
#include <fstream>
#include <functional>
#include <iostream>
#include <queue>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

using namespace std;


// ==========================================================
// ALGORITMO DE WELFORD
// ==========================================================

struct Estadistica {

    long n = 0;

    double media = 0;
    double m2 = 0;

    void agregar(double x) {

        n++;

        double d = x - media;

        media += d / n;

        m2 += d * (x - media);
    }

    double desviacion() const {

        return n > 1
            ? sqrt(max(0.0, m2 / (n - 1)))
            : 0;
    }
};


// ==========================================================
// REPRESENTACION DE UNA ARISTA
// ==========================================================

struct Arista {

    string id;
    string nombre;
    string tipo;

    long long u;
    long long v;

    double longitud_m;

    Estadistica vel;
};


// ==========================================================
// VELOCIDAD SUPUESTA POR TIPO DE VIA (igual que config.REF_POR_TIPO)
// ==========================================================

double referenciaPorTipo(const string& tipoCompleto) {

    // OSM puede traer varios tipos: "residential / tertiary" -> el primero
    string tipo = tipoCompleto.substr(0, tipoCompleto.find(" / "));

    static const unordered_map<string, double> ref = {
        {"primary", 45}, {"secondary", 40}, {"tertiary", 35},
        {"residential", 30}, {"unclassified", 30},
        {"living_street", 20}, {"service", 20}
    };

    auto it = ref.find(tipo);

    return it == ref.end() ? 30.0 : it->second;
}


// ==========================================================
// LECTURA DE ARCHIVOS CSV
// ==========================================================

vector<string> partirCSV(const string& linea) {

    vector<string> campos;

    string actual;

    bool entreComillas = false;

    for (size_t i = 0; i < linea.size(); i++) {

        char c = linea[i];

        if (c == '"') {

            if (
                entreComillas &&
                i + 1 < linea.size() &&
                linea[i + 1] == '"'
            ) {

                actual += '"';
                i++;

            } else {

                entreComillas = !entreComillas;
            }

        } else if (c == ',' && !entreComillas) {

            campos.push_back(actual);

            actual.clear();

        } else if (c != '\r') {

            actual += c;
        }
    }

    campos.push_back(actual);

    return campos;
}


// ==========================================================
// CLASE GRAFO VIAL
// ==========================================================

class GrafoVial {

public:

    vector<Arista> aristas;

    // Nodo -> indices de las aristas conectadas
    unordered_map<long long, vector<int>> adyacencia;

    // Identificador de arista -> indice
    unordered_map<string, int> porId;


    // ------------------------------------------------------
    // AGREGAR UNA ARISTA
    // ------------------------------------------------------

    void agregarArista(const Arista& a) {

        if (porId.count(a.id)) {

            throw runtime_error(
                "Arista duplicada: " + a.id
            );
        }

        if (
            !isfinite(a.longitud_m) ||
            a.longitud_m < 0
        ) {

            throw runtime_error(
                "Longitud invalida: " + a.id
            );
        }

        int i = static_cast<int>(aristas.size());

        aristas.push_back(a);

        porId[a.id] = i;

        // Grafo no dirigido
        adyacencia[a.u].push_back(i);

        adyacencia[a.v].push_back(i);
    }


    // ------------------------------------------------------
    // REGISTRAR UNA OBSERVACION
    // ------------------------------------------------------

    bool registrarObservacion(
        const string& edgeId,
        double velKmh
    ) {

        if (!isfinite(velKmh) || velKmh < 0) {

            throw runtime_error(
                "Velocidad invalida en: " + edgeId
            );
        }

        auto it = porId.find(edgeId);

        if (it == porId.end()) {

            return false;
        }

        aristas[it->second].vel.agregar(velKmh);

        return true;
    }


    // ------------------------------------------------------
    // BFS - COMPONENTES CONEXAS
    // ------------------------------------------------------

    int componentesConexas() const {

        unordered_set<long long> visitado;

        int componentes = 0;

        for (const auto& entrada : adyacencia) {

            long long inicio = entrada.first;

            if (visitado.count(inicio)) {

                continue;
            }

            componentes++;

            queue<long long> cola;

            cola.push(inicio);

            visitado.insert(inicio);

            while (!cola.empty()) {

                long long x = cola.front();

                cola.pop();

                for (int i : adyacencia.at(x)) {

                    const Arista& a = aristas[i];

                    long long y =
                        a.u == x ? a.v : a.u;

                    if (visitado.insert(y).second) {

                        cola.push(y);
                    }
                }
            }
        }

        return componentes;
    }


    // ------------------------------------------------------
    // DIJKSTRA - RUTA DE MENOR TIEMPO
    // ------------------------------------------------------

    double rutaMasRapida(
        long long origen,
        long long destino,
        vector<int>& ruta,
        double velPorDefecto = 30
    ) const {

        ruta.clear();

        if (
            !adyacencia.count(origen) ||
            !adyacencia.count(destino)
        ) {

            return -1;
        }

        if (
            !isfinite(velPorDefecto) ||
            velPorDefecto <= 0
        ) {

            throw runtime_error(
                "Velocidad por defecto invalida"
            );
        }

        unordered_map<long long, double> dist;

        unordered_map<long long, int> llegoPor;

        using Par = pair<double, long long>;

        priority_queue<
            Par,
            vector<Par>,
            greater<Par>
        > pq;

        dist[origen] = 0;

        pq.push({0, origen});

        while (!pq.empty()) {

            auto [d, x] = pq.top();

            pq.pop();

            // Ignorar distancias desactualizadas
            if (d > dist.at(x)) {

                continue;
            }

            if (x == destino) {

                break;
            }

            for (int i : adyacencia.at(x)) {

                const Arista& a = aristas[i];

                // Media observada (Welford) o velocidad supuesta por tipo
                double vel = a.vel.n > 0

                    ? max(a.vel.media, 1.0)

                    : (a.tipo.empty() ? velPorDefecto : referenciaPorTipo(a.tipo));

                // Tiempo estimado en segundos
                double tiempo =
                    a.longitud_m / (vel / 3.6);

                long long y =
                    a.u == x ? a.v : a.u;

                double nuevoTiempo = d + tiempo;

                if (
                    !dist.count(y) ||
                    nuevoTiempo < dist.at(y)
                ) {

                    dist[y] = nuevoTiempo;

                    llegoPor[y] = i;

                    pq.push({
                        nuevoTiempo,
                        y
                    });
                }
            }
        }

        // No existe una ruta
        if (!dist.count(destino)) {

            return -1;
        }

        // Reconstruir la ruta desde el destino
        for (
            long long x = destino;
            x != origen;
        ) {

            int i = llegoPor.at(x);

            ruta.push_back(i);

            const Arista& a = aristas[i];

            x = a.u == x ? a.v : a.u;
        }

        reverse(ruta.begin(), ruta.end());

        return dist.at(destino);
    }
};


// ==========================================================
// FUNCION PRINCIPAL
// ==========================================================

int main(int argc, char* argv[]) {

    if (argc != 3 && argc != 5) {

        cerr << "Uso: " << argv[0]
             << " aristas.csv observaciones.csv"
             << " [origen destino]\n";

        return 1;
    }

    try {

        GrafoVial g;

        string linea;


        // --------------------------------------------------
        // CARGAR ARISTAS
        // --------------------------------------------------

        ifstream fa(argv[1]);

        if (!fa.is_open()) {

            throw runtime_error(
                "No se pudo abrir aristas.csv"
            );
        }

        // Ignorar encabezado
        getline(fa, linea);

        while (getline(fa, linea)) {

            auto c = partirCSV(linea);

            if (c.size() < 6) {

                continue;
            }

            g.agregarArista({

                c[0],

                c[3],

                c[4],

                stoll(c[1]),

                stoll(c[2]),

                stod(c[5]),

                {}
            });
        }

        fa.close();

        if (g.aristas.empty()) {

            throw runtime_error(
                "El archivo no contiene aristas"
            );
        }


        // --------------------------------------------------
        // CARGAR OBSERVACIONES
        // --------------------------------------------------

        ifstream fo(argv[2]);

        if (!fo.is_open()) {

            throw runtime_error(
                "No se pudo abrir observaciones.csv"
            );
        }

        getline(fo, linea);

        long leidas = 0;

        long sinArista = 0;

        long simuladas = 0;

        long noSimuladas = 0;

        while (getline(fo, linea)) {

            auto c = partirCSV(linea);

            if (c.size() < 7) {

                continue;
            }

            leidas++;

            if (c[6] == "1") {

                simuladas++;

            } else {

                noSimuladas++;
            }

            if (
                !g.registrarObservacion(
                    c[0],
                    stod(c[4])
                )
            ) {

                sinArista++;
            }
        }

        fo.close();


        // --------------------------------------------------
        // ESTADISTICAS GENERALES
        // --------------------------------------------------

        auto conDatos = count_if(

            g.aristas.begin(),

            g.aristas.end(),

            [](const Arista& a) {

                return a.vel.n > 0;
            }
        );

        cout << "\n====================================\n";

        cout << " PROYECTO PUNO - ANALISIS VIAL\n";

        cout << "====================================\n\n";

        cout << "Nodos: "
             << g.adyacencia.size()
             << "\n";

        cout << "Aristas: "
             << g.aristas.size()
             << "\n";

        cout << "Componentes conexas: "
             << g.componentesConexas()
             << "\n";

        cout << "Observaciones leidas: "
             << leidas
             << "\n";

        cout << "Observaciones sin arista: "
             << sinArista
             << "\n";

        cout << "Aristas con datos: "
             << conDatos
             << "\n";

        cout << "Observaciones simuladas: "
             << simuladas
             << "\n";

        cout << "Observaciones no simuladas: "
             << noSimuladas
             << "\n";

        if (simuladas > 0) {

            cout << "\nAVISO: El dataset contiene "
                 << "datos simulados.\n";
        }

        if (simuladas > 0 && noSimuladas > 0) {

            cout << "Las estadisticas combinan "
                 << "ambos tipos de datos.\n";
        }


        // --------------------------------------------------
        // IDENTIFICAR LAS ARISTAS MAS LENTAS
        // --------------------------------------------------

        vector<int> orden;

        for (
            int i = 0;
            i < static_cast<int>(g.aristas.size());
            i++
        ) {

            if (g.aristas[i].vel.n >= 3) {

                orden.push_back(i);
            }
        }

        sort(
            orden.begin(),
            orden.end(),

            [&](int a, int b) {

                return g.aristas[a].vel.media <
                       g.aristas[b].vel.media;
            }
        );

        cout << "\nARISTAS MAS LENTAS\n";

        cout << "Minimo 3 observaciones\n\n";

        if (orden.empty()) {

            cout << "No hay suficientes datos.\n";
        }

        size_t limite = min<size_t>(
            5,
            orden.size()
        );

        for (size_t k = 0; k < limite; k++) {

            const Arista& a = g.aristas[orden[k]];

            cout << k + 1 << ". "

                 << a.nombre << "\n"

                 << "   ID: " << a.id << "\n"

                 << "   Media: "
                 << a.vel.media << " km/h\n"

                 << "   Desviacion: "
                 << a.vel.desviacion() << " km/h\n"

                 << "   Observaciones: "
                 << a.vel.n << "\n\n";
        }


        // --------------------------------------------------
        // CALCULAR RUTA MAS RAPIDA
        // --------------------------------------------------

        if (argc == 5) {

            long long origen = stoll(argv[3]);

            long long destino = stoll(argv[4]);

            vector<int> ruta;

            double tiempo = g.rutaMasRapida(

                origen,

                destino,

                ruta
            );

            cout << "\nRUTA MAS RAPIDA\n\n";

            cout << "Origen: " << origen << "\n";

            cout << "Destino: " << destino << "\n";

            if (tiempo < 0) {

                cout << "No existe una ruta "
                     << "entre esos nodos.\n";

            } else {

                double distancia = 0;

                for (int i : ruta) {

                    distancia +=
                        g.aristas[i].longitud_m;
                }

                cout << "Aristas recorridas: "
                     << ruta.size()
                     << "\n";

                cout << "Distancia total: "
                     << distancia
                     << " metros\n";

                cout << "Tiempo estimado: "
                     << tiempo / 60
                     << " minutos\n\n";

                cout << "Trayecto:\n";

                for (int i : ruta) {

                    const Arista& a = g.aristas[i];

                    cout << " -> "
                         << a.nombre
                         << " [" << a.id << "]";

                    if (a.vel.n == 0) {

                        cout << " (velocidad estimada)";
                    }

                    cout << "\n";
                }
            }
        }

        return 0;

    } catch (const exception& e) {

        cerr << "Error: "
             << e.what()
             << "\n";

        return 1;
    }
}
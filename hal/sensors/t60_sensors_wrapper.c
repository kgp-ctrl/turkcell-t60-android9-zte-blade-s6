/*
 * Turkcell T60 (P839T60) Android 9 Sensor HAL Wrapper
 *
 * Wraps the stock ZTE Blade S6 / msm8916 Cywee sensor HAL (sensors.msm8916.orig.so)
 * and natively exposes Turkcell T60's built-in environmental hardware sensors
 * from the Cywee STM32 sensor hub (/sys/class/input/input0/t60_env):
 *   - Barometric Pressure (hPa)       [SENSOR_TYPE_PRESSURE = 6]
 *   - Ambient Temperature (deg C)     [SENSOR_TYPE_AMBIENT_TEMPERATURE = 13]
 *   - Relative Humidity   (%)         [SENSOR_TYPE_RELATIVE_HUMIDITY = 12]
 *
 * License: Apache-2.0 / MIT (open-source for Turkcell T60 Android 9 port)
 */

/* Freestanding ARM32 integer types (zero host libc header dependency) */
typedef unsigned char      uint8_t;
typedef unsigned short     uint16_t;
typedef int                int32_t;
typedef unsigned int       uint32_t;
typedef long long          int64_t;
typedef unsigned int       size_t;
#define NULL ((void *)0)

/* ---- Minimal POSIX / Bionic declarations (zero glibc struct ABI dependency!) ---- */
#define O_RDONLY 0
#define O_WRONLY 1
#define RTLD_NOW 2
#define CLOCK_BOOTTIME 7
#define POLLIN 0x0001
#define ANDROID_LOG_INFO 4
#define ANDROID_LOG_ERROR 6

typedef long ssize_t;
typedef int32_t clockid_t;
typedef unsigned long nfds_t;

struct timespec {
    long tv_sec;
    long tv_nsec;
};

struct pollfd {
    int fd;
    short events;
    short revents;
};

extern void *dlopen(const char *filename, int flags);
extern void *dlsym(void *handle, const char *symbol);
extern int dlclose(void *handle);
extern int open(const char *pathname, int flags, ...);
extern ssize_t read(int fd, void *buf, size_t count);
extern ssize_t write(int fd, const void *buf, size_t count);
extern int close(int fd);
extern int pipe(int pipefd[2]);
extern int poll(struct pollfd *fds, nfds_t nfds, int timeout);
extern int clock_gettime(clockid_t clk_id, struct timespec *tp);
extern int pthread_create(void *thread, const void *attr, void *(*start_routine)(void *), void *arg);
extern int pthread_join(long thread, void **retval);
extern void *malloc(size_t size);
extern void free(void *ptr);
extern void *memcpy(void *dst, const void *src, size_t n);
extern void *memset(void *s, int c, size_t n);
extern int __android_log_print(int prio, const char *tag, const char *fmt, ...);

/* ---- Exact AOSP Pie ARM32 Hardware / Sensors HAL ABI (verified bit-for-bit) ---- */
#define HARDWARE_MODULE_TAG 0x48574d54 /* 'HWMT' */
#define HARDWARE_DEVICE_TAG 0x48574454 /* 'HWDT' */
#define SENSORS_HARDWARE_MODULE_ID "sensors"

#define SENSOR_TYPE_META_DATA            0
#define SENSOR_TYPE_PRESSURE             6
#define SENSOR_TYPE_RELATIVE_HUMIDITY   12
#define SENSOR_TYPE_AMBIENT_TEMPERATURE 13
#define META_DATA_FLUSH_COMPLETE         1

#define SENSOR_FLAG_CONTINUOUS_MODE      0
#define SENSOR_FLAG_ON_CHANGE_MODE       2

#define T60_HANDLE_PRESSURE     0x100
#define T60_HANDLE_TEMPERATURE  0x101
#define T60_HANDLE_HUMIDITY     0x102

struct hw_module_t;
struct hw_device_t;

struct hw_module_methods_t {
    int (*open)(const struct hw_module_t *module, const char *id, struct hw_device_t **device);
};

/* Exactly 128 bytes on ARM32 */
struct hw_module_t {
    uint32_t tag;
    uint16_t module_api_version;
    uint16_t hal_api_version;
    const char *id;
    const char *name;
    const char *author;
    struct hw_module_methods_t *methods;
    void *dso;
    uint32_t reserved[32 - 7];
};

/* Exactly 64 bytes on ARM32 */
struct hw_device_t {
    uint32_t tag;
    uint32_t version;
    struct hw_module_t *module;
    uint32_t reserved[12];
    int (*close)(struct hw_device_t *device);
};

/* Exactly 68 bytes on ARM32 (verified against sensors.msm8916.so) */
struct sensor_t {
    const char *name;
    const char *vendor;
    int version;
    int handle;
    int type;
    float maxRange;
    float resolution;
    float power;
    int32_t minDelay;
    uint32_t fifoReservedEventCount;
    uint32_t fifoMaxEventCount;
    const char *stringType;
    const char *requiredPermission;
    int32_t maxDelay;
    uint32_t flags;
    void *reserved[2];
};

/* Exactly 104 bytes on ARM32 */
typedef struct sensors_event_t {
    int32_t version;
    int32_t sensor;
    int32_t type;
    int32_t reserved0;
    int64_t timestamp;
    union {
        float data[16];
        struct {
            int32_t what;
            int32_t sensor;
        } meta_data;
    };
    uint32_t flags;
    uint32_t reserved1[3];
} sensors_event_t;

/* Exactly 116 bytes on ARM32 (verified against sensors.msm8916.so open_sensors memset 0x74) */
struct sensors_poll_device_1 {
    struct hw_device_t common;
    int (*activate)(struct sensors_poll_device_1 *dev, int sensor_handle, int enabled);
    int (*setDelay)(struct sensors_poll_device_1 *dev, int sensor_handle, int64_t sampling_period_ns);
    int (*poll)(struct sensors_poll_device_1 *dev, sensors_event_t *data, int count);
    int (*batch)(struct sensors_poll_device_1 *dev, int sensor_handle, int flags,
                 int64_t sampling_period_ns, int64_t max_report_latency_ns);
    int (*flush)(struct sensors_poll_device_1 *dev, int sensor_handle);
    int (*inject_sensor_data)(struct sensors_poll_device_1 *dev, const sensors_event_t *data);
    void (*reserved_procs[7])(void);
};

/* Exactly 132 bytes on ARM32 (verified against HMI size 132) */
struct sensors_module_t {
    struct hw_module_t common;
    int (*get_sensors_list)(struct sensors_module_t *module, struct sensor_t const **list);
};

/* Compile-time ABI assertions */
typedef char assert_hw_mod_sz[(sizeof(struct hw_module_t) == 128) ? 1 : -1];
typedef char assert_hw_dev_sz[(sizeof(struct hw_device_t) == 64) ? 1 : -1];
typedef char assert_sensor_t_sz[(sizeof(struct sensor_t) == 68) ? 1 : -1];
typedef char assert_event_t_sz[(sizeof(sensors_event_t) == 104) ? 1 : -1];
typedef char assert_poll_dev_sz[(sizeof(struct sensors_poll_device_1) == 116) ? 1 : -1];
typedef char assert_sensors_mod_sz[(sizeof(struct sensors_module_t) == 132) ? 1 : -1];

/* ---- Wrapper state ---- */
#define LOG_TAG "T60SensorsHAL"
#define ORIG_HAL_PATH "/vendor/lib/hw/sensors.msm8916.orig.so"
#define MAX_SENSORS 64

static char g_env_sysfs[64] = "/sys/class/input/input0/t60_env";

static int find_t60_env_sysfs(void) {
    char path[64] = "/sys/class/input/input0/t60_env";
    for (int i = 0; i < 8; i++) {
        path[22] = (char)('0' + i);
        int fd = open(path, O_RDONLY);
        if (fd >= 0) {
            close(fd);
            memcpy(g_env_sysfs, path, sizeof(g_env_sysfs));
            return 0;
        }
    }
    return -1;
}

static void *g_orig_dl = NULL;
static struct sensors_module_t *g_orig_mod = NULL;
static struct sensor_t g_sensor_list[MAX_SENSORS];
static int g_sensor_count = 0;

static const struct sensor_t g_t60_extra_sensors[3] = {
    {
        .name = "Turkcell T60 Barometer",
        .vendor = "Turkcell T60 / Cywee",
        .version = 1,
        .handle = T60_HANDLE_PRESSURE,
        .type = SENSOR_TYPE_PRESSURE,
        .maxRange = 1100.0f,
        .resolution = 0.1f,
        .power = 0.05f,
        .minDelay = 200000,
        .fifoReservedEventCount = 0,
        .fifoMaxEventCount = 0,
        .stringType = "android.sensor.pressure",
        .requiredPermission = "",
        .maxDelay = 5000000,
        .flags = SENSOR_FLAG_CONTINUOUS_MODE,
        .reserved = {0, 0}
    },
    {
        .name = "Turkcell T60 Ambient Temperature",
        .vendor = "Turkcell T60 / Cywee",
        .version = 1,
        .handle = T60_HANDLE_TEMPERATURE,
        .type = SENSOR_TYPE_AMBIENT_TEMPERATURE,
        .maxRange = 85.0f,
        .resolution = 0.01f,
        .power = 0.05f,
        .minDelay = 200000,
        .fifoReservedEventCount = 0,
        .fifoMaxEventCount = 0,
        .stringType = "android.sensor.ambient_temperature",
        .requiredPermission = "",
        .maxDelay = 5000000,
        .flags = SENSOR_FLAG_ON_CHANGE_MODE,
        .reserved = {0, 0}
    },
    {
        .name = "Turkcell T60 Relative Humidity",
        .vendor = "Turkcell T60 / Cywee",
        .version = 1,
        .handle = T60_HANDLE_HUMIDITY,
        .type = SENSOR_TYPE_RELATIVE_HUMIDITY,
        .maxRange = 100.0f,
        .resolution = 0.01f,
        .power = 0.05f,
        .minDelay = 200000,
        .fifoReservedEventCount = 0,
        .fifoMaxEventCount = 0,
        .stringType = "android.sensor.relative_humidity",
        .requiredPermission = "",
        .maxDelay = 5000000,
        .flags = SENSOR_FLAG_ON_CHANGE_MODE,
        .reserved = {0, 0}
    }
};

struct t60_poll_context {
    struct sensors_poll_device_1 dev;
    struct sensors_poll_device_1 *orig;
    int ev_pipe[2];
    int wake_pipe[2];
    volatile int running;
    volatile int en_press;
    volatile int en_temp;
    volatile int en_humid;
    volatile int force_temp;
    volatile int force_humid;
    volatile int delay_ms;
    long orig_tid[4];
    long env_tid[4];
};

static int64_t now_boottime_ns(void) {
    struct timespec ts;
    ts.tv_sec = 0;
    ts.tv_nsec = 0;
    clock_gettime(CLOCK_BOOTTIME, &ts);
    return (int64_t)ts.tv_sec * 1000000000LL + (int64_t)ts.tv_nsec;
}

static int parse_int(const char **p, int *out) {
    const char *s = *p;
    int neg = 0, val = 0, any = 0;
    while (*s == ' ' || *s == '\t' || *s == '\r' || *s == '\n') s++;
    if (*s == '-') { neg = 1; s++; }
    else if (*s == '+') { s++; }
    while (*s >= '0' && *s <= '9') {
        val = val * 10 + (*s - '0');
        any = 1;
        s++;
    }
    *p = s;
    if (!any) return 0;
    *out = neg ? -val : val;
    return 1;
}

static int read_t60_env(int *press_raw, int *temp_raw, int *humid_raw) {
    char buf[128];
    int fd = open(g_env_sysfs, O_RDONLY);
    if (fd < 0) return -1;
    ssize_t n = read(fd, buf, sizeof(buf) - 1);
    close(fd);
    if (n <= 0) return -1;
    buf[n] = '\0';
    const char *p = buf;
    if (!parse_int(&p, press_raw)) return -1;
    if (!parse_int(&p, temp_raw)) return -1;
    if (!parse_int(&p, humid_raw)) return -1;
    return 0;
}

static void set_press_hw_enable(int en) {
    int fd = open(g_env_sysfs, O_WRONLY);
    if (fd >= 0) {
        const char *s = en ? "1\n" : "0\n";
        (void)write(fd, s, 2);
        close(fd);
    }
}

static int write_full(int fd, const void *buf, size_t len) {
    const uint8_t *p = (const uint8_t *)buf;
    size_t left = len;
    while (left > 0) {
        ssize_t w = write(fd, p, left);
        if (w <= 0) return -1;
        p += w;
        left -= (size_t)w;
    }
    return 0;
}

static void emit_event(struct t60_poll_context *ctx, int handle, int type, float value, int64_t ts) {
    sensors_event_t ev;
    memset(&ev, 0, sizeof(ev));
    ev.version = (int32_t)sizeof(sensors_event_t);
    ev.sensor = handle;
    ev.type = type;
    ev.timestamp = ts;
    ev.data[0] = value;
    (void)write_full(ctx->ev_pipe[1], &ev, sizeof(ev));
}

static void emit_flush_complete(struct t60_poll_context *ctx, int handle) {
    sensors_event_t ev;
    memset(&ev, 0, sizeof(ev));
    ev.version = (int32_t)sizeof(sensors_event_t);
    ev.sensor = 0;
    ev.type = SENSOR_TYPE_META_DATA;
    ev.timestamp = 0;
    ev.meta_data.what = META_DATA_FLUSH_COMPLETE;
    ev.meta_data.sensor = handle;
    (void)write_full(ctx->ev_pipe[1], &ev, sizeof(ev));
}

static void wake_env_thread(struct t60_poll_context *ctx) {
    char c = 'W';
    (void)write(ctx->wake_pipe[1], &c, 1);
}

static void *orig_reader_thread(void *arg) {
    struct t60_poll_context *ctx = (struct t60_poll_context *)arg;
    sensors_event_t buf[16];
    while (ctx->running) {
        int n = ctx->orig->poll(ctx->orig, buf, 16);
        if (n > 0) {
            if (write_full(ctx->ev_pipe[1], buf, (size_t)n * sizeof(sensors_event_t)) < 0)
                break;
        }
    }
    return NULL;
}

static void *env_reader_thread(void *arg) {
    struct t60_poll_context *ctx = (struct t60_poll_context *)arg;
    struct pollfd pfd;
    int last_temp = -999999;
    int last_humid = -999999;
    char drain[32];

    pfd.fd = ctx->wake_pipe[0];
    pfd.events = POLLIN;

    while (ctx->running) {
        int any = ctx->en_press || ctx->en_temp || ctx->en_humid;
        if (!any) {
            /* Zero CPU wakeups while environmental sensors are inactive */
            (void)poll(&pfd, 1, -1);
            if (pfd.revents & POLLIN) (void)read(ctx->wake_pipe[0], drain, sizeof(drain));
            continue;
        }

        int press_raw = 0, temp_raw = 0, humid_raw = 0;
        if (read_t60_env(&press_raw, &temp_raw, &humid_raw) == 0) {
            int64_t ts = now_boottime_ns();
            if (ctx->en_press && press_raw > 3000 && press_raw < 12000) {
                emit_event(ctx, T60_HANDLE_PRESSURE, SENSOR_TYPE_PRESSURE,
                           (float)press_raw * 0.1f, ts);
            }
            if (ctx->en_temp && temp_raw > -4000 && temp_raw < 8500) {
                if (ctx->force_temp || temp_raw != last_temp) {
                    ctx->force_temp = 0;
                    last_temp = temp_raw;
                    emit_event(ctx, T60_HANDLE_TEMPERATURE, SENSOR_TYPE_AMBIENT_TEMPERATURE,
                               (float)temp_raw * 0.01f, ts);
                }
            }
            if (ctx->en_humid && humid_raw > 0 && humid_raw <= 10000) {
                if (ctx->force_humid || humid_raw != last_humid) {
                    ctx->force_humid = 0;
                    last_humid = humid_raw;
                    emit_event(ctx, T60_HANDLE_HUMIDITY, SENSOR_TYPE_RELATIVE_HUMIDITY,
                               (float)humid_raw * 0.01f, ts);
                }
            }
        }

        int d = ctx->delay_ms;
        if (d < 200) d = 200;
        if (d > 2000) d = 2000;
        if (poll(&pfd, 1, d) > 0 && (pfd.revents & POLLIN)) {
            (void)read(ctx->wake_pipe[0], drain, sizeof(drain));
        }
    }
    return NULL;
}

static int is_t60_handle(int handle) {
    return (handle == T60_HANDLE_PRESSURE ||
            handle == T60_HANDLE_TEMPERATURE ||
            handle == T60_HANDLE_HUMIDITY);
}

static int wrapper_activate(struct sensors_poll_device_1 *dev, int handle, int enabled) {
    struct t60_poll_context *ctx = (struct t60_poll_context *)dev;
    if (is_t60_handle(handle)) {
        int en = enabled ? 1 : 0;
        if (handle == T60_HANDLE_PRESSURE) {
            ctx->en_press = en;
            set_press_hw_enable(en);
        } else if (handle == T60_HANDLE_TEMPERATURE) {
            ctx->en_temp = en;
            if (en) ctx->force_temp = 1;
        } else if (handle == T60_HANDLE_HUMIDITY) {
            ctx->en_humid = en;
            if (en) ctx->force_humid = 1;
        }
        wake_env_thread(ctx);
        return 0;
    }
    return ctx->orig->activate(ctx->orig, handle, enabled);
}

static int wrapper_setDelay(struct sensors_poll_device_1 *dev, int handle, int64_t ns) {
    struct t60_poll_context *ctx = (struct t60_poll_context *)dev;
    if (is_t60_handle(handle)) {
        int ms = (int)(ns / 1000000LL);
        if (ms < 200) ms = 200;
        if (ms > 2000) ms = 2000;
        ctx->delay_ms = ms;
        wake_env_thread(ctx);
        return 0;
    }
    return ctx->orig->setDelay(ctx->orig, handle, ns);
}

static int wrapper_batch(struct sensors_poll_device_1 *dev, int handle, int flags,
                         int64_t sampling_period_ns, int64_t max_report_latency_ns) {
    struct t60_poll_context *ctx = (struct t60_poll_context *)dev;
    if (is_t60_handle(handle)) {
        (void)flags;
        (void)max_report_latency_ns;
        return wrapper_setDelay(dev, handle, sampling_period_ns);
    }
    if (ctx->orig->batch)
        return ctx->orig->batch(ctx->orig, handle, flags, sampling_period_ns, max_report_latency_ns);
    return ctx->orig->setDelay(ctx->orig, handle, sampling_period_ns);
}

static int wrapper_flush(struct sensors_poll_device_1 *dev, int handle) {
    struct t60_poll_context *ctx = (struct t60_poll_context *)dev;
    if (is_t60_handle(handle)) {
        emit_flush_complete(ctx, handle);
        return 0;
    }
    if (ctx->orig->flush)
        return ctx->orig->flush(ctx->orig, handle);
    return -22;
}

static int wrapper_poll(struct sensors_poll_device_1 *dev, sensors_event_t *data, int count) {
    struct t60_poll_context *ctx = (struct t60_poll_context *)dev;
    if (count <= 0) return 0;

    /* Read at least 1 complete event (blocking), then return */
    uint8_t *dst = (uint8_t *)data;
    size_t got = 0;
    while (got < sizeof(sensors_event_t)) {
        ssize_t r = read(ctx->ev_pipe[0], dst + got, sizeof(sensors_event_t) - got);
        if (r <= 0) return -1;
        got += (size_t)r;
    }
    return 1;
}

static int wrapper_close(struct hw_device_t *dev) {
    struct t60_poll_context *ctx = (struct t60_poll_context *)dev;
    if (!ctx) return 0;
    ctx->running = 0;
    if (ctx->en_press) set_press_hw_enable(0);
    wake_env_thread(ctx);
    close(ctx->ev_pipe[0]);
    close(ctx->ev_pipe[1]);
    close(ctx->wake_pipe[0]);
    close(ctx->wake_pipe[1]);
    if (ctx->orig && ctx->orig->common.close)
        ctx->orig->common.close(&ctx->orig->common);
    free(ctx);
    return 0;
}

static int ensure_orig_loaded(void) {
    if (g_orig_mod) return 0;
    g_orig_dl = dlopen(ORIG_HAL_PATH, RTLD_NOW);
    if (!g_orig_dl) {
        __android_log_print(ANDROID_LOG_ERROR, LOG_TAG, "Failed to dlopen %s", ORIG_HAL_PATH);
        return -1;
    }
    g_orig_mod = (struct sensors_module_t *)dlsym(g_orig_dl, "HMI");
    if (!g_orig_mod) {
        __android_log_print(ANDROID_LOG_ERROR, LOG_TAG, "Failed to find HMI in %s", ORIG_HAL_PATH);
        return -1;
    }
    return 0;
}

static int wrapper_get_sensors_list(struct sensors_module_t *module, struct sensor_t const **list) {
    (void)module;
    if (ensure_orig_loaded() < 0) return 0;
    if (g_sensor_count == 0) {
        const struct sensor_t *orig_list = NULL;
        int n = g_orig_mod->get_sensors_list(g_orig_mod, &orig_list);
        if (n < 0) n = 0;
        if (n > MAX_SENSORS - 3) n = MAX_SENSORS - 3;
        if (n > 0 && orig_list) {
            memcpy(g_sensor_list, orig_list, (size_t)n * sizeof(struct sensor_t));
        }
        /* Auto-detect /sys/class/input/inputN/t60_env before advertising the 3 T60 env sensors */
        if (find_t60_env_sysfs() == 0) {
            memcpy(&g_sensor_list[n], g_t60_extra_sensors, sizeof(g_t60_extra_sensors));
            g_sensor_count = n + 3;
            __android_log_print(ANDROID_LOG_INFO, LOG_TAG,
                                "Loaded %d Cywee sensors + 3 Turkcell T60 env sensors (%s)", n, g_env_sysfs);
        } else {
            g_sensor_count = n;
            __android_log_print(ANDROID_LOG_INFO, LOG_TAG,
                                "t60_env not found, exposing %d base sensors only", n);
        }
    }
    *list = g_sensor_list;
    return g_sensor_count;
}

static int wrapper_open(const struct hw_module_t *module, const char *id, struct hw_device_t **device) {
    if (ensure_orig_loaded() < 0) return -1;

    struct hw_device_t *orig_hw = NULL;
    int rc = g_orig_mod->common.methods->open(&g_orig_mod->common, id, &orig_hw);
    if (rc != 0 || !orig_hw) return rc ? rc : -1;

    struct t60_poll_context *ctx = (struct t60_poll_context *)malloc(sizeof(*ctx));
    if (!ctx) return -12;
    memset(ctx, 0, sizeof(*ctx));

    ctx->orig = (struct sensors_poll_device_1 *)orig_hw;
    if (pipe(ctx->ev_pipe) != 0 || pipe(ctx->wake_pipe) != 0) {
        free(ctx);
        return -1;
    }

    ctx->dev.common.tag = HARDWARE_DEVICE_TAG;
    ctx->dev.common.version = orig_hw->version;
    ctx->dev.common.module = (struct hw_module_t *)module;
    ctx->dev.common.close = wrapper_close;
    ctx->dev.activate = wrapper_activate;
    ctx->dev.setDelay = wrapper_setDelay;
    ctx->dev.poll = wrapper_poll;
    ctx->dev.batch = wrapper_batch;
    ctx->dev.flush = wrapper_flush;

    ctx->running = 1;
    ctx->delay_ms = 500;

    pthread_create(ctx->orig_tid, NULL, orig_reader_thread, ctx);
    pthread_create(ctx->env_tid, NULL, env_reader_thread, ctx);

    *device = &ctx->dev.common;
    __android_log_print(ANDROID_LOG_INFO, LOG_TAG, "Turkcell T60 Sensor HAL wrapper opened (api=0x%x)", orig_hw->version);
    return 0;
}

static struct hw_module_methods_t wrapper_module_methods = {
    .open = wrapper_open
};

__attribute__((visibility("default")))
struct sensors_module_t HMI = {
    .common = {
        .tag = HARDWARE_MODULE_TAG,
        .module_api_version = 1,
        .hal_api_version = 0,
        .id = SENSORS_HARDWARE_MODULE_ID,
        .name = "Turkcell T60 Sensor HAL Wrapper",
        .author = "Turkcell T60 Android 9 Port",
        .methods = &wrapper_module_methods,
        .dso = NULL,
        .reserved = {0}
    },
    .get_sensors_list = wrapper_get_sensors_list
};

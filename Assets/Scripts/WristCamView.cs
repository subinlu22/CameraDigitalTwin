using System;
using System.Net;
using System.Net.Sockets;
using System.Threading;
using UnityEngine;

// =============================================================
// [손목 카메라 화면] 실물 흰 팔 손목 카메라 영상을 게임 화면 작은 창에 띄움 (11/25)
//   위치: 처음엔 왼쪽 위(상태 줄 아래). 제목 줄을 끌어서 옮기면 그 자리를 기억함 (오른쪽 패널을 가리지 않게)
//
// 흐름: 로봇 조종 패널(Tools/so101_bridge)이 카메라를 열고 → 작은 JPEG(320x240)을 UDP 5065로 1초에 15번 보냄
//       → (별도 스레드) 받은 바이트를 최신 1장만 보관 → (Update, 메인 스레드) 텍스처로 바꿈 → (OnGUI) 그리기
// ※ 카메라는 한 프로그램만 열 수 있어서 유니티가 직접 열지 않고 패널에서 받음 (자동 집기·기록기와 같이 써도 안 부딪힘)
// ※ 1.5초 넘게 안 오면 "패널을 켜 주세요" 표시. 키: F3 = 창 보이기/숨기기
// 장면에 넣지 않아도 플레이 시작 때 자동으로 붙음 (RobotPanelButton과 같은 방식)
// =============================================================
public class WristCamView : MonoBehaviour
{
    public bool show = true;
    public int port = 5065;                 // so101_config.json wrist_camera.udp_out과 같아야 함
    public float width = 320;               // 1080p 기준 창 너비 (높이는 4:3)

    UdpClient udp;
    Thread rx;
    volatile bool running;
    readonly object lk = new object();
    byte[] latest;                          // 받은 최신 JPEG (스레드끼리 주고받음)
    float lastFrameTime = -10f;
    bool gotNew;
    Texture2D tex;
    GUIStyle label;
    Vector2 pos = new Vector2(-1, -1);       // 창 왼쪽 위 (1080p 기준). -1 = 처음 자리
    bool dragging; Vector2 dragOff;

    static readonly Color Fill = new Color(.04f, .055f, .075f, .88f), Edge = new Color(1, 1, 1, .16f);
    static readonly Color Ink = new Color32(0xF2, 0xF5, 0xF8, 255), Muted = new Color32(0xAA, 0xB5, 0xC1, 255);
    static readonly Color Cyan = new Color32(0x5F, 0xD4, 0xE8, 255);

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void AutoAdd()
    {
        if (FindFirstObjectByType<RobotJointTester>() && !FindFirstObjectByType<WristCamView>())
            new GameObject("WristCamView").AddComponent<WristCamView>();
    }

    void Start()
    {
        tex = new Texture2D(2, 2, TextureFormat.RGB24, false);
        try
        {
            udp = new UdpClient(new IPEndPoint(IPAddress.Loopback, port));
            running = true;
            rx = new Thread(RxLoop) { IsBackground = true };
            rx.Start();
            Debug.Log($"[손목 카메라] UDP {port} 받기 시작");
        }
        catch (Exception e) { Debug.LogWarning($"[손목 카메라] UDP {port}를 못 엶: {e.Message}"); }
    }

    void RxLoop()
    {
        var any = new IPEndPoint(IPAddress.Any, 0);
        while (running)
        {
            try
            {
                byte[] b = udp.Receive(ref any);
                lock (lk) { latest = b; gotNew = true; }
            }
            catch (SocketException) { }
            catch (ObjectDisposedException) { return; }
            catch (Exception) { }
        }
    }

    void Update()
    {
        var kb = UnityEngine.InputSystem.Keyboard.current;     // 이 프로젝트는 새 Input System만 씀
        if (kb != null && kb.f3Key.wasPressedThisFrame) show = !show;
        byte[] b = null;
        lock (lk) if (gotNew) { b = latest; gotNew = false; }
        if (b != null && tex.LoadImage(b)) lastFrameTime = Time.unscaledTime;   // LoadImage = JPEG → 텍스처 (크기 자동)
    }

    static void Box(Rect r, Color c) { var old = GUI.color; GUI.color = c; GUI.DrawTexture(r, Texture2D.whiteTexture); GUI.color = old; }

    void OnGUI()
    {
        if (!show) return;
        if (label == null)
        {
            Font semi = Resources.Load<Font>("Fonts/SUIT-SemiBold");
            label = new GUIStyle(GUI.skin.label) { font = semi, fontSize = 12, alignment = TextAnchor.MiddleLeft, normal = { textColor = Ink } };
        }
        float k = Mathf.Clamp(Screen.height / 1080f, 0.8f, 2f);
        GUI.matrix = Matrix4x4.Scale(new Vector3(k, k, 1));
        float sw = Screen.width / k, sh = Screen.height / k;
        float h = width * 3f / 4f;
        if (pos.x < 0) pos = new Vector2(PlayerPrefs.GetFloat("WristCamX", 16), PlayerPrefs.GetFloat("WristCamY", 66));
        pos.x = Mathf.Clamp(pos.x, 0, sw - width); pos.y = Mathf.Clamp(pos.y, 0, sh - h - 24);
        var r = new Rect(pos.x, pos.y, width, h + 24);
        // 제목 줄 끌어서 옮기기
        var title = new Rect(r.x, r.y, r.width, 24);
        var ev = Event.current;
        if (ev.type == EventType.MouseDown && title.Contains(ev.mousePosition)) { dragging = true; dragOff = ev.mousePosition - pos; ev.Use(); }
        else if (ev.type == EventType.MouseDrag && dragging) { pos = ev.mousePosition - dragOff; ev.Use(); }
        else if (ev.type == EventType.MouseUp && dragging)
        { dragging = false; PlayerPrefs.SetFloat("WristCamX", pos.x); PlayerPrefs.SetFloat("WristCamY", pos.y); ev.Use(); }
        Box(r, Fill);
        Box(new Rect(r.x, r.y, r.width, 1), Edge); Box(new Rect(r.x, r.yMax - 1, r.width, 1), Edge);
        Box(new Rect(r.x, r.y, 1, r.height), Edge); Box(new Rect(r.xMax - 1, r.y, 1, r.height), Edge);
        Box(new Rect(r.x, r.y, 2, 24), Cyan);
        bool live = Time.unscaledTime - lastFrameTime < 1.5f;
        GUI.Label(new Rect(r.x + 10, r.y + 2, r.width - 20, 20), live ? "손목 카메라 (실물)" : "손목 카메라 — 로봇 조종 패널을 켜 주세요", label);
        var img = new Rect(r.x + 1, r.y + 24, r.width - 2, h - 1);
        if (live) GUI.DrawTexture(img, tex, ScaleMode.ScaleToFit);
        else { var old = label.normal.textColor; label.normal.textColor = Muted; label.alignment = TextAnchor.MiddleCenter;
               GUI.Label(img, "영상 없음 (F3 숨기기)", label); label.alignment = TextAnchor.MiddleLeft; label.normal.textColor = old; }
    }

    void OnDestroy()
    {
        running = false;
        try { udp?.Close(); } catch { }
        if (tex) Destroy(tex);
    }
}

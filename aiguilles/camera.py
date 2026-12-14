"""Accès aux caméras. Chaque caméra a : lire() -> image BGR (numpy) ou None, et fermer().

  ueye    : IDS uEye (UI-3580LE-C-HQ) via IDS Software Suite / uEye Cockpit -> pip install pyueye
  ids     : même caméra via IDS peak -> pip install ids_peak ids_peak_ipl
  webcam  : caméra vue par Windows comme une webcam
  dossier : rejoue les images d'un dossier (tester tout le poste sans caméra)
Une seule application à la fois peut ouvrir une caméra IDS : fermez uEye Cockpit avant.
"""
import time
import os
from pathlib import Path
import cv2
import numpy as np


class CameraUeye:
    def __init__(self, exposition_us=None):
        from pyueye import ueye
        self.u = ueye
        self.h = ueye.HIDS(0)
        if ueye.is_InitCamera(self.h, None) != ueye.IS_SUCCESS:
            raise RuntimeError("Caméra absente : vérifiez qu'elle est branchée et qu'aucun autre logiciel ne l'utilise.")
        ueye.is_SetColorMode(self.h, ueye.IS_CM_BGR8_PACKED)
        si = ueye.SENSORINFO(); ueye.is_GetSensorInfo(self.h, si)
        self.w, self.hh = int(si.nMaxWidth), int(si.nMaxHeight)   # 2592 x 1944
        rect = ueye.IS_RECT()
        rect.s32X, rect.s32Y = ueye.int(0), ueye.int(0)
        rect.s32Width, rect.s32Height = ueye.int(self.w), ueye.int(self.hh)
        ueye.is_AOI(self.h, ueye.IS_AOI_IMAGE_SET_AOI, rect, ueye.sizeof(rect))
        if exposition_us:
            ueye.is_Exposure(self.h, ueye.IS_EXPOSURE_CMD_SET_EXPOSURE, ueye.double(exposition_us / 1000.0), 8)
        else:
            ueye.is_SetAutoParameter(self.h, ueye.IS_SET_ENABLE_AUTO_SHUTTER, ueye.double(1), ueye.double(0))
            ueye.is_SetAutoParameter(self.h, ueye.IS_SET_ENABLE_AUTO_GAIN, ueye.double(1), ueye.double(0))
        self.mem, self.mid = ueye.c_mem_p(), ueye.int()
        ueye.is_AllocImageMem(self.h, self.w, self.hh, 24, self.mem, self.mid)
        ueye.is_SetImageMem(self.h, self.mem, self.mid)
        ueye.is_CaptureVideo(self.h, ueye.IS_DONT_WAIT)
        self.pitch = ueye.INT()
        ueye.is_InquireImageMem(self.h, self.mem, self.mid, ueye.INT(), ueye.INT(), ueye.INT(), self.pitch)

    def lire(self):
        data = self.u.get_data(self.mem, self.w, self.hh, 24, self.pitch, copy=True)
        return np.reshape(data, (self.hh, int(self.pitch.value) // 3, 3))[:, :self.w].copy()

    def fermer(self):
        u = self.u
        u.is_StopLiveVideo(self.h, u.IS_FORCE_VIDEO_STOP)
        u.is_FreeImageMem(self.h, self.mem, self.mid)
        u.is_ExitCamera(self.h)


class CameraIdsPeak:
    def __init__(self, exposition_us=None):
        from ids_peak import ids_peak, ids_peak_ipl_extension
        from ids_peak_ipl import ids_peak_ipl
        self.p, self.ext, self.ipl = ids_peak, ids_peak_ipl_extension, ids_peak_ipl
        ids_peak.Library.Initialize()
        dm = ids_peak.DeviceManager.Instance(); dm.Update()
        if dm.Devices().empty():
            ids_peak.Library.Close()
            raise RuntimeError("Aucune caméra IDS trouvée dans IDS peak.")
        self.dev = dm.Devices()[0].OpenDevice(ids_peak.DeviceAccessType_Control)
        self.nm = self.dev.RemoteDevice().NodeMaps()[0]
        if exposition_us:
            try:
                self.nm.FindNode("ExposureTime").SetValue(float(exposition_us))
            except Exception as e:
                print("Exposition non réglée :", e)
        self.ds = self.dev.DataStreams()[0].OpenDataStream()
        taille = self.nm.FindNode("PayloadSize").Value()
        for _ in range(max(3, self.ds.NumBuffersAnnouncedMinRequired())):
            self.ds.QueueBuffer(self.ds.AllocAndAnnounceBuffer(taille))
        self.ds.StartAcquisition()
        self.nm.FindNode("AcquisitionStart").Execute()

    def lire(self):
        buf = self.ds.WaitForFinishedBuffer(5000)
        img = self.ext.BufferToImage(buf)
        bgr = img.ConvertTo(self.ipl.PixelFormatName_BGRa8).get_numpy_3D()[:, :, :3].copy()
        self.ds.QueueBuffer(buf)
        return bgr

    def fermer(self):
        try:
            self.nm.FindNode("AcquisitionStop").Execute()
            self.ds.StopAcquisition(self.p.AcquisitionStopMode_Default)
            self.ds.Flush(self.p.DataStreamFlushMode_DiscardAll)
            for b in self.ds.AnnouncedBuffers():
                self.ds.RevokeBuffer(b)
        except Exception:
            pass
        self.p.Library.Close()


class CameraWebcam:
    def __init__(self, index=0):
        self.cap = cv2.VideoCapture(index, cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 4000); self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 3000)

    def lire(self):
        ok, img = self.cap.read()
        return img if ok else None

    def fermer(self):
        self.cap.release()


class CameraDossier:
    """Simulation : renvoie les images d'un dossier une par une (en boucle).
    pause_s > 0 : chaque image est renvoyée pendant pause_s secondes avant la suivante,
    comme un connecteur posé sous la caméra puis remplacé (test de l'interface sans caméra)."""

    def __init__(self, dossier, pause_s=0.0):
        ext = {".jpg", ".jpeg", ".png", ".bmp"}
        self.fichiers = sorted(p for p in Path(dossier).iterdir() if p.suffix.lower() in ext)
        if not self.fichiers:
            raise RuntimeError(f"Aucune image dans {dossier}")
        self.i = 0
        self.pause_s = float(pause_s or 0)
        self._debut, self._img = None, None

    def lire(self):
        if self.pause_s > 0:
            maintenant = time.monotonic()
            if self._img is None or maintenant - self._debut >= self.pause_s:
                f = self.fichiers[self.i % len(self.fichiers)]; self.i += 1
                self._img, self._debut = cv2.imread(str(f)), maintenant
            return self._img.copy()
        f = self.fichiers[self.i % len(self.fichiers)]; self.i += 1
        return cv2.imread(str(f))

    def fermer(self):
        pass


def ouvrir(cfg):
    """cfg = section 'camera' de station.yaml."""
    t = cfg.get("type", "ueye")
    if t == "ueye":
        return CameraUeye(cfg.get("exposition_us"))
    if t == "ids":
        return CameraIdsPeak(cfg.get("exposition_us"))
    if t == "webcam":
        return CameraWebcam(cfg.get("index", 0))
    if t == "dossier":
        return CameraDossier(cfg["dossier"], cfg.get("pause_s", 0))
    raise ValueError(f"type de caméra inconnu : {t}")


def nettete(image):
    """Variance du laplacien : plus c'est haut, plus l'image est nette."""
    return float(cv2.Laplacian(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())

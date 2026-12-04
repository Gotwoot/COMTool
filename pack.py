import os, sys, shutil, subprocess
sys.path.insert(1,"./COMTool/")
from COMTool import version, i18n
import zipfile
import shutil
import re


if sys.version_info < (3, 7):
    print("only support python >= 3.7, but now is {}".format(sys.version_info))
    sys.exit(1)

# when execute packed executable program(./dist/comtool) warning missing package, add here to resolve
hidden_imports = [
    # "pyqtgraph.graphicsItems.PlotItem.plotConfigTemplate_pyqt5", # fixed in latest pyinstaller-hooks-contrib
    # "pyqtgraph.graphicsItems.ViewBox.axisCtrlTemplate_pyqt5",
    # "pyqtgraph.imageview.ImageViewTemplate_pyqt5",
    "babel.numbers"
]


# use current interpreter to call pyinstaller/pyi-makespec,
# so it works even if python Scripts dir is not in PATH (e.g. git bash / user install)
PYINSTALLER = [sys.executable, "-m", "PyInstaller"]
PYI_MAKESPEC = [sys.executable, "-m", "PyInstaller.utils.cliutils.makespec"]

linux_out = "comtool_ubuntu_v{}.tar.xz".format(version.__version__)
macos_out = "comtool_macos_v{}.dmg".format(version.__version__)
windows_out = "comtool_windows_v{}.7z".format(version.__version__)

def zip(out, path):
    out = os.path.abspath(out)
    cwd = os.getcwd()
    os.chdir(os.path.dirname(path))
    with zipfile.ZipFile(out,'w', zipfile.ZIP_DEFLATED) as target:
        for i in os.walk(os.path.basename(path)):
            for n in i[2]:
                target.write(os.path.join(i[0],n))
    os.chdir(cwd)

def find_7z():
    for name in ("7z", "7za", "7zr"):
        exe = shutil.which(name)
        if exe:
            return exe
    return None

def zip_7z(out, path):
    out = os.path.abspath(out)
    seven_z = find_7z()
    if not seven_z:
        # 7z not installed, fallback to python zipfile
        out = os.path.splitext(out)[0] + ".zip"
        print("-- 7z not found, fallback to zip:", out)
        zip(out, path)
        return out
    cwd = os.getcwd()
    os.chdir(os.path.dirname(path))
    ret = subprocess.call([seven_z, "a", "-t7z", "-mx=9", out, os.path.basename(path)])
    os.chdir(cwd)
    if ret != 0:
        raise Exception("7z compress failed")
    return out

def upadte_spec_bundle(spec_path, items = {}, plist_items={}):
    with open(spec_path) as f:
        spec = f.read()
    def BUNDLE(*args, **kw_args):
        kw_args.update(items)
        if "info_plist" in kw_args:
            kw_args["info_plist"].update(plist_items)
        else:
            kw_args["info_plist"] = plist_items
        bundle_str_args = ""
        for arg in args:
            if type(arg) == str and arg != "exe" and arg != "coll":
                bundle_str_args += f'"{arg}", \n'
            else:
                bundle_str_args += f'{arg}, \n'
        for k, v in kw_args.items():
            if type(v) == str:
                bundle_str_args += f'{k}="{v}",\n'
            else:
                bundle_str_args += f'{k}={v},\n'
        return bundle_str_args

    match = re.findall(r'BUNDLE\((.*?)\)', spec, flags=re.MULTILINE|re.DOTALL)
    if len(match) <= 0:
        raise Exception("no BUNDLE found in spec, please check code")
    code =f'app = BUNDLE({match[0]})'
    vars = {
        "BUNDLE": BUNDLE,
        "exe": "exe",
        "coll": "coll"
    }
    exec(code, vars)
    final_str = vars["app"]

    def re_replace(c):
        print(c[0])
        return f'BUNDLE({final_str})'

    final_str = re.sub(r'BUNDLE\((.*)\)', re_replace, spec, flags=re.I|re.MULTILINE|re.DOTALL)
    print(final_str)

    with open(spec_path, "w") as f:
        f.write(spec)

def pack():
    # update translate
    i18n.main("finish")

    if os.path.exists("COMTool/__pycache__"):
        shutil.rmtree("COMTool/__pycache__")

    hidden_imports_args = []
    for item in hidden_imports:
        hidden_imports_args += ["--hidden-import", item]
    if sys.platform.startswith("win32"):
        cmd = PYINSTALLER + hidden_imports_args + ["-p", "COMTool", "--add-data=COMTool/assets;assets", "--add-data=COMTool/locales;locales", "--add-data=COMTool/protocols;protocols", "--add-data=README.MD;./", "--add-data=README_ZH.MD;./", "-i=COMTool/assets/logo.ico", "-w", "COMTool/Main.py", "-n", "comtool"]
    elif sys.platform.startswith("darwin"):
        # macos not case insensitive, so can not contain comtool file and COMTool dir, so we copy to binary root dir
        cmd = PYI_MAKESPEC + hidden_imports_args + ["-p", "COMTool", "--add-data=COMTool/assets:assets", "--add-data=COMTool/locales:locales", "--add-data=COMTool/protocols:protocols", "--add-data=README_ZH.MD:./", "--add-data=README.MD:./", "-i=COMTool/assets/logo.icns", "-w", "COMTool/Main.py", "-n", "comtool"]
        ret = subprocess.call(cmd)
        if ret != 0:
            raise Exception("pack failed")
        print("-- update bundle for macos build")
        upadte_spec_bundle("comtool.spec", 
            items = {
                "version": version.__version__
            },
            plist_items = {
                "LSMultipleInstancesProhibited": False,
                "CFBundleShortVersionString": version.__version__
            }) # enable multi instance support
        print("-- update bundle for macos build complete")
        cmd = PYINSTALLER + ["comtool.spec"]
    else:
        cmd = PYINSTALLER + hidden_imports_args + ["-p", "COMTool", "--add-data=COMTool/assets:assets", "--add-data=COMTool/locales:locales", "--add-data=COMTool/protocols:protocols", "--add-data=README.MD:./", "--add-data=README_ZH.MD:./", "-i=COMTool/assets/logo.ico", "-w", "COMTool/Main.py", "-n", "comtool"]

    cmd.append("--noconfirm")
    print("-- execute:", " ".join(cmd))
    ret = subprocess.call(cmd)
    if ret != 0:
        raise Exception("pack failed")

    if sys.platform.startswith("darwin"):
        if os.path.exists("./dist/comtool 0.0.0.dmg"):
            os.remove("./dist/comtool 0.0.0.dmg")
        ret = os.system('npm install --global create-dmg')
        if ret != 0:
            raise Exception("pack failed")
        ret = os.system('create-dmg ./dist/comtool.app ./dist')
        # not check ret, for create-dmg no certifacate will cause fail too, if generate fail
        # the next copy command will fail
        print("files in dist dir:", os.listdir("dist"))
        shutil.copyfile("./dist/comtool 0.0.0.dmg", macos_out)
    elif sys.platform.startswith("win32"):
        # zip(windows_out, "dist/comtool")
        zip_7z(windows_out, "dist/comtool")
    else:
        cmd = "cd dist && tar -Jcf {} comtool/ && mv {} ../ && cd ..".format(linux_out, linux_out)
        ret = os.system(cmd)
        if ret != 0:
            raise Exception("pack failed")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        os_name = sys.argv[1]
        if os_name.startswith("ubuntu"):
            if os_name != "ubuntu-latest":
                linux_out_new = linux_out.replace("ubuntu", os_name.replace("-", "_"))
                os.rename(linux_out, linux_out_new)
                linux_out = linux_out_new
            print(linux_out)
        elif os_name.startswith("windows"):
            if os_name != "windows-latest":
                windows_out_new = windows_out.replace("windows", os_name.replace("-", "_"))
                os.rename(windows_out, windows_out_new)
                windows_out = windows_out_new
            print(windows_out)
        elif os_name.startswith("macos"):
            macos_version = os_name.split("-")[1]
            if macos_version.isdigit() and int(macos_version) < 14:
                macos_out_new = macos_out.replace("macos", "macos_x64")
            else:   # github actions macos-latest is using M1 chip
                macos_out_new = macos_out.replace("macos", "macos_arm64")
            os.rename(macos_out, macos_out_new)
            macos_out = macos_out_new
            print(macos_out)
        else:
            sys.exit(1)
    else:
        pack()


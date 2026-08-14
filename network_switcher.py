import tkinter as tk
from tkinter import messagebox, ttk
import subprocess
import json
import os
import sys
import re

CONFIG_FILE = os.path.join(os.path.dirname(sys.executable), "network_profiles.json") if getattr(sys, 'frozen', False) else os.path.join(os.path.dirname(__file__), "network_profiles.json")

DEFAULT_PROFILES = [
    {"name": "默认/自动获取", "ip": "", "mask": "", "gateway": "", "dns": "", "dns_backup": ""},
    {"name": "国内常用", "ip": "192.168.1.100", "mask": "255.255.255.0", "gateway": "192.168.1.1", "dns": "114.114.114.114", "dns_backup": "114.114.114.115"},
    {"name": "阿里DNS", "ip": "", "mask": "", "gateway": "", "dns": "223.5.5.5", "dns_backup": "223.6.6.6"},
    {"name": "腾讯DNS", "ip": "", "mask": "", "gateway": "", "dns": "119.29.29.29", "dns_backup": "119.29.29.98"},
    {"name": "Google DNS", "ip": "", "mask": "", "gateway": "", "dns": "8.8.8.8", "dns_backup": "8.8.4.4"},
]

def load_profiles():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            pass
    return DEFAULT_PROFILES.copy()

def save_profiles(profiles):
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(profiles, f, ensure_ascii=False, indent=2)

def get_active_network_adapter():
    try:
        result = subprocess.run(['netsh', 'interface', 'show', 'interface'],
                              capture_output=True, text=True, encoding='utf-8')
        lines = result.stdout.strip().split('\n')
        for line in lines:
            if '已连接' in line or 'Connected' in line:
                parts = re.split(r'\s{2,}', line.strip())
                for part in reversed(parts):
                    if part and part not in ['已连接', 'Connected', 'Enabled', 'Disabled']:
                        return part
        return "以太网"
    except:
        return "以太网"

def set_network_config(adapter, ip, mask, gateway, dns, dns_backup):
    try:
        if ip and gateway:
            subprocess.run(f'netsh interface ip set address name="{adapter}" source=static addr={ip} mask={mask} gateway={gateway}',
                         check=True, capture_output=True, shell=True)
        elif not ip and not gateway:
            subprocess.run(f'netsh interface ip set address name="{adapter}" source=dhcp',
                         check=True, capture_output=True, shell=True)

        if dns:
            subprocess.run(f'netsh interface ip set dns name="{adapter}" source=static addr={dns} index=1',
                         check=True, capture_output=True, shell=True)
            if dns_backup:
                subprocess.run(f'netsh interface ip add dns name="{adapter}" addr={dns_backup} index=2',
                             check=True, capture_output=True, shell=True)
            else:
                subprocess.run(f'netsh interface ip set dns name="{adapter}" source=dhcp',
                             check=True, capture_output=True, shell=True)
        else:
            subprocess.run(f'netsh interface ip set dns name="{adapter}" source=dhcp',
                         check=True, capture_output=True, shell=True)
        return True
    except Exception as e:
        return str(e)

def is_admin():
    try:
        import ctypes
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

def request_admin():
    import ctypes
    try:
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, " ".join(sys.argv), None, 1)
        sys.exit()
    except:
        pass

class NetworkSwitcherApp:
    def __init__(self, root):
        self.root = root
        self.root.title("网络配置切换工具")
        self.root.geometry("500x400")
        self.root.resizable(False, False)
        
        self.profiles = load_profiles()
        self.adapter = get_active_network_adapter()
        self.edit_mode = False
        self.temp_profiles = self.profiles.copy()
        
        self.setup_ui()
        
        if not is_admin():
            self.root.wm_withdraw()
            if messagebox.askyesno("需要管理员权限", 
                "此程序需要管理员权限来修改网络配置。\n是否现在以管理员身份重新启动？"):
                request_admin()
            else:
                sys.exit()
            self.root.wm_deiconify()
    
    def setup_ui(self):
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        title_label = ttk.Label(main_frame, text="网络配置切换工具", 
                               font=('Microsoft YaHei', 16, 'bold'))
        title_label.pack(pady=(0, 10))
        
        adapter_frame = ttk.Frame(main_frame)
        adapter_frame.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(adapter_frame, text="网卡:").pack(side=tk.LEFT)
        self.adapter_var = tk.StringVar(value=self.adapter)
        adapter_combo = ttk.Combobox(adapter_frame, textvariable=self.adapter_var,
                                     values=self.get_adapters(), width=20, state='readonly')
        adapter_combo.pack(side=tk.LEFT, padx=(5, 0))
        adapter_combo.bind('<<ComboboxSelected>>', lambda e: setattr(self, 'adapter', self.adapter_var.get()))
        
        list_frame = ttk.LabelFrame(main_frame, text="预设方案", padding="10")
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.profile_listbox = tk.Listbox(list_frame, yscrollcommand=scrollbar.set,
                                          font=('Microsoft YaHei', 10), height=8)
        self.profile_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.profile_listbox.yview)
        
        self.update_profile_list()
        self.profile_listbox.bind('<Double-Button-1>', lambda e: self.apply_selected())
        
        info_frame = ttk.Frame(main_frame)
        info_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.info_label = ttk.Label(info_frame, text="选择方案后点击应用", 
                                   foreground='gray')
        self.info_label.pack()
        
        self.profile_listbox.bind('<<ListboxSelect>>', self.on_select)
        
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X)
        
        self.apply_btn = ttk.Button(btn_frame, text="应用所选配置", command=self.apply_selected)
        self.apply_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 5))
        
        self.edit_btn = ttk.Button(btn_frame, text="编辑方案", command=self.toggle_edit)
        self.edit_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 5))
        
        self.refresh_btn = ttk.Button(btn_frame, text="刷新网卡", command=self.refresh_adapters)
        self.refresh_btn.pack(side=tk.LEFT, expand=True, fill=tk.X)
        
        self.status_label = ttk.Label(main_frame, text="", foreground='blue')
        self.status_label.pack(pady=(10, 0))
    
    def get_adapters(self):
        try:
            result = subprocess.run(['netsh', 'interface', 'show', 'interface'], 
                                  capture_output=True, text=True, encoding='utf-8')
            adapters = []
            for line in result.stdout.strip().split('\n')[3:]:
                parts = line.split()
                if len(parts) >= 4:
                    adapters.append(parts[3])
            return adapters if adapters else ["以太网"]
        except:
            return ["以太网"]
    
    def refresh_adapters(self):
        self.adapter = get_active_network_adapter()
        self.adapter_var.set(self.adapter)
    
    def update_profile_list(self):
        self.profile_listbox.delete(0, tk.END)
        for p in self.temp_profiles:
            self.profile_listbox.insert(tk.END, p['name'])
    
    def on_select(self, event):
        selection = self.profile_listbox.curselection()
        if selection:
            idx = selection[0]
            p = self.temp_profiles[idx]
            ip = p.get('ip', '') or '自动获取'
            mask = p.get('mask', '') or '自动获取'
            gw = p.get('gateway', '') or '自动获取'
            dns = p.get('dns', '') or '自动获取'
            dns2 = p.get('dns_backup', '') or '无'
            info = f"IP: {ip}  掩码: {mask}  网关: {gw}  DNS: {dns}  备用DNS: {dns2}"
            self.info_label.config(text=info)
    
    def toggle_edit(self):
        self.edit_mode = not self.edit_mode
        if self.edit_mode:
            self.edit_btn.config(text="保存编辑")
            self.apply_btn.config(state='disabled')
            messagebox.showinfo("编辑模式", "双击方案名称可编辑，或点击删除按钮移除。\n再次点击\"保存编辑\"退出编辑模式。")
        else:
            self.profiles = self.temp_profiles.copy()
            save_profiles(self.profiles)
            self.edit_btn.config(text="编辑方案")
            self.apply_btn.config(state='normal')
            messagebox.showinfo("保存成功", "方案已保存")
    
    def apply_selected(self):
        if self.edit_mode:
            self.edit_selected()
            return
            
        selection = self.profile_listbox.curselection()
        if not selection:
            messagebox.showwarning("未选择", "请先选择一个方案")
            return
        
        idx = selection[0]
        profile = self.profiles[idx]
        
        result = set_network_config(self.adapter, profile.get('ip', ''), profile.get('mask', '255.255.255.0'), 
                                    profile.get('gateway', ''), profile.get('dns', ''), profile.get('dns_backup', ''))
        
        if result is True:
            self.status_label.config(text=f"✓ 已应用: {profile['name']}", foreground='green')
            self.root.update()
            self.root.after(3000, lambda: self.status_label.config(text=""))
        else:
            messagebox.showerror("错误", f"应用配置失败:\n{result}")
    
    def edit_selected(self):
        selection = self.profile_listbox.curselection()
        if not selection:
            return
        
        idx = selection[0]
        profile = self.temp_profiles[idx]
        
        edit_window = tk.Toplevel(self.root)
        edit_window.title("编辑方案")
        edit_window.geometry("400x420")
        edit_window.resizable(False, False)
        edit_window.transient(self.root)
        edit_window.grab_set()
        
        main_frame = ttk.Frame(edit_window, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        row = 0
        ttk.Label(main_frame, text="方案名称:").grid(row=row, column=0, sticky=tk.W, pady=3)
        name_entry = ttk.Entry(main_frame, width=30)
        name_entry.insert(0, profile.get('name', ''))
        name_entry.grid(row=row, column=1, pady=3)
        
        row += 1
        ttk.Label(main_frame, text="IP地址:").grid(row=row, column=0, sticky=tk.W, pady=3)
        ip_entry = ttk.Entry(main_frame, width=30)
        ip_entry.insert(0, profile.get('ip', ''))
        ip_entry.grid(row=row, column=1, pady=3)
        
        row += 1
        ttk.Label(main_frame, text="子网掩码:").grid(row=row, column=0, sticky=tk.W, pady=3)
        mask_entry = ttk.Entry(main_frame, width=30)
        mask_entry.insert(0, profile.get('mask', '255.255.255.0'))
        mask_entry.grid(row=row, column=1, pady=3)
        
        row += 1
        ttk.Label(main_frame, text="网关地址:").grid(row=row, column=0, sticky=tk.W, pady=3)
        gw_entry = ttk.Entry(main_frame, width=30)
        gw_entry.insert(0, profile.get('gateway', ''))
        gw_entry.grid(row=row, column=1, pady=3)
        
        row += 1
        ttk.Label(main_frame, text="主DNS:").grid(row=row, column=0, sticky=tk.W, pady=3)
        dns_entry = ttk.Entry(main_frame, width=30)
        dns_entry.insert(0, profile.get('dns', ''))
        dns_entry.grid(row=row, column=1, pady=3)
        
        row += 1
        ttk.Label(main_frame, text="备用DNS:").grid(row=row, column=0, sticky=tk.W, pady=3)
        dns2_entry = ttk.Entry(main_frame, width=30)
        dns2_entry.insert(0, profile.get('dns_backup', ''))
        dns2_entry.grid(row=row, column=1, pady=3)
        
        def save_edit():
            self.temp_profiles[idx] = {
                'name': name_entry.get() or profile.get('name', ''),
                'ip': ip_entry.get(),
                'mask': mask_entry.get(),
                'gateway': gw_entry.get(),
                'dns': dns_entry.get(),
                'dns_backup': dns2_entry.get()
            }
            self.update_profile_list()
            edit_window.destroy()
        
        btn_frame = ttk.Frame(main_frame)
        btn_frame.grid(row=row+1, column=0, columnspan=2, pady=20)
        ttk.Button(btn_frame, text="保存", command=save_edit).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="删除", command=lambda: [self.temp_profiles.pop(idx), 
                                                           self.update_profile_list(), 
                                                           edit_window.destroy()]).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="取消", command=edit_window.destroy).pack(side=tk.LEFT, padx=5)

if __name__ == "__main__":
    root = tk.Tk()
    app = NetworkSwitcherApp(root)
    root.mainloop()

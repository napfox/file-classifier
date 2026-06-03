import os
import sys
import shutil
from datetime import datetime

def get_file_info(file_path):
    """获取文件的基本信息"""
    stat = os.stat(file_path)
    return {
        'size': stat.st_size,
        'created_time': datetime.fromtimestamp(stat.st_ctime),
        'modified_time': datetime.fromtimestamp(stat.st_mtime),
        'extension': os.path.splitext(file_path)[1].lower().strip('.')
    }

def generate_classify_plan(directory, mode, params, include_subdirs=False, exclude_extensions=None):
    """
    生成文件分类计划（不实际执行）
    
    参数:
        directory (str): 目标文件夹路径
        mode (str): 分类模式：'extension'按扩展名，'date'按日期，'size'按大小
        params (dict): 分类参数
        include_subdirs (bool): 是否递归处理子目录
        exclude_extensions (list): 排除的文件扩展名列表
    
    返回:
        list: 分类计划列表，每个元素是 (源文件路径, 目标文件路径)
    """
    classify_plan = []
    
    # 遍历目录
    if include_subdirs:
        for root, dirs, files in os.walk(directory):
            for filename in files:
                file_path = os.path.join(root, filename)
                process_file_for_classify(file_path, directory, mode, params, exclude_extensions, classify_plan)
    else:
        for filename in os.listdir(directory):
            file_path = os.path.join(directory, filename)
            if os.path.isfile(file_path):
                process_file_for_classify(file_path, directory, mode, params, exclude_extensions, classify_plan)
    
    return classify_plan

def process_file_for_classify(file_path, root_dir, mode, params, exclude_extensions, classify_plan):
    """处理单个文件，生成分类条目"""
    filename = os.path.basename(file_path)
    file_info = get_file_info(file_path)
    
    # 排除指定扩展名
    if exclude_extensions and file_info['extension'] in exclude_extensions:
        return
    
    # 根据分类模式确定目标文件夹
    if mode == 'extension':
        # 按扩展名分类
        if not file_info['extension']:
            target_folder = "无扩展名文件"
        else:
            target_folder = file_info['extension'].upper() + " 文件"
    
    elif mode == 'date':
        # 按日期分类
        date_format = params.get('date_format', '%Y-%m')  # 默认按年月
        target_folder = file_info['created_time'].strftime(date_format)
    
    elif mode == 'size':
        # 按大小分类
        size = file_info['size']
        size_ranges = params.get('size_ranges', [
            (1024*1024, "小于1MB"),
            (10*1024*1024, "1MB-10MB"),
            (100*1024*1024, "10MB-100MB"),
            (float('inf'), "大于100MB")
        ])
        
        for threshold, folder_name in size_ranges:
            if size < threshold:
                target_folder = folder_name
                break
    
    else:
        return
    
    # 构建目标路径
    target_path = os.path.join(root_dir, target_folder, filename)
    
    # 如果源和目标相同，跳过
    if file_path == target_path:
        return
    
    classify_plan.append((file_path, target_path))

def show_classify_preview(classify_plan):
    """显示分类预览"""
    if not classify_plan:
        print("\n没有找到需要分类的文件")
        return False
    
    # 统计各目标文件夹的文件数量
    folder_stats = {}
    for _, target_path in classify_plan:
        folder = os.path.dirname(target_path)
        folder_name = os.path.basename(folder)
        folder_stats[folder_name] = folder_stats.get(folder_name, 0) + 1
    
    print(f"\n找到 {len(classify_plan)} 个文件需要分类：")
    print("-" * 60)
    print("目标文件夹".ljust(30) + "文件数量")
    print("-" * 60)
    for folder, count in sorted(folder_stats.items()):
        print(f"{folder.ljust(30)}{count}")
    print("-" * 60)
    
    # 显示前10个文件的详细移动信息
    if len(classify_plan) > 0:
        print("\n前10个文件的移动预览：")
        print("-" * 80)
        for i, (source, target) in enumerate(classify_plan[:10]):
            source_name = os.path.basename(source)
            target_folder = os.path.basename(os.path.dirname(target))
            print(f"{source_name:40} -> {target_folder}/")
        if len(classify_plan) > 10:
            print(f"... 还有 {len(classify_plan)-10} 个文件")
        print("-" * 80)
    
    print("\n以上是预览效果，尚未执行文件移动操作")
    return True

def execute_classify(classify_plan, move_files=True, overwrite=False):
    """执行文件分类操作"""
    success_count = 0
    created_folders = set()
    
    for source_path, target_path in classify_plan:
        try:
            # 创建目标文件夹（如果不存在）
            target_dir = os.path.dirname(target_path)
            if target_dir not in created_folders and not os.path.exists(target_dir):
                os.makedirs(target_dir)
                created_folders.add(target_dir)
            
            # 检查目标文件是否已存在
            if os.path.exists(target_path) and not overwrite:
                print(f"警告：文件 {os.path.basename(target_path)} 已存在，跳过")
                continue
            
            # 移动或复制文件
            if move_files:
                shutil.move(source_path, target_path)
            else:
                shutil.copy2(source_path, target_path)
            
            success_count += 1
        except Exception as e:
            print(f"处理失败 {os.path.basename(source_path)}: {str(e)}")
    
    print(f"\n分类完成！成功: {success_count}/{len(classify_plan)}")
    print(f"创建了 {len(created_folders)} 个新文件夹")

def get_user_input():
    """获取用户输入的所有配置信息"""
    print("=" * 60)
    print("智能批量文件分类工具 v1.0")
    print("支持：按扩展名分类 | 按创建日期分类 | 按文件大小分类")
    print("=" * 60)
    
    # 选择分类模式
    while True:
        mode_input = input("\n请选择分类模式：\n1. 按文件扩展名分类\n2. 按创建日期分类\n3. 按文件大小分类\n请输入数字(1/2/3): ").strip()
        if mode_input in ['1', '2', '3']:
            mode_map = {'1': 'extension', '2': 'date', '3': 'size'}
            mode = mode_map[mode_input]
            break
        print("输入无效，请输入1、2或3")
    
    # 获取目标目录
    default_dir = os.getcwd()
    directory = input(f"\n请输入目标文件夹路径（回车使用当前目录: {default_dir}）: ").strip()
    if not directory:
        directory = default_dir
    
    # 检查目录是否存在
    if not os.path.isdir(directory):
        print(f"错误：目录 {directory} 不存在")
        sys.exit(1)
    
    # 获取分类参数
    params = {}
    if mode == 'date':
        print("\n日期分类格式选项：")
        print("1. 按年分类 (如: 2026)")
        print("2. 按年月分类 (如: 2026-05)")
        print("3. 按年月日分类 (如: 2026-05-15)")
        while True:
            date_option = input("请选择日期格式(1/2/3，默认2): ").strip()
            if date_option in ['', '1', '2', '3']:
                date_format_map = {'1': '%Y', '2': '%Y-%m', '3': '%Y-%m-%d'}
                params['date_format'] = date_format_map.get(date_option, '%Y-%m')
                break
            print("输入无效，请输入1、2或3")
    
    # 是否处理子目录
    include_subdirs_input = input("\n是否处理子目录中的文件？(y/n，默认n): ").strip().lower()
    include_subdirs = include_subdirs_input == 'y'
    
    # 排除特定扩展名
    exclude_input = input("\n请输入要排除的文件类型（用逗号分隔，如 exe,bat，回车不排除）: ").strip()
    exclude_extensions = None
    if exclude_input:
        exclude_extensions = [ext.strip().lower() for ext in exclude_input.split(',')]
    
    # 选择操作方式（移动/复制）
    while True:
        operation_input = input("\n请选择操作方式：\n1. 移动文件（原文件将被移走）\n2. 复制文件（原文件保留）\n请输入数字(1/2，默认1): ").strip()
        if operation_input in ['', '1', '2']:
            move_files = operation_input != '2'
            break
        print("输入无效，请输入1或2")
    
    # 显示配置信息
    print("\n" + "=" * 60)
    print("当前配置：")
    mode_name_map = {'extension': '按扩展名分类', 'date': '按创建日期分类', 'size': '按文件大小分类'}
    print(f"分类模式: {mode_name_map[mode]}")
    print(f"目标目录: {os.path.abspath(directory)}")
    print(f"包含子目录: {'是' if include_subdirs else '否'}")
    if exclude_extensions:
        print(f"排除文件类型: {', '.join(exclude_extensions)}")
    print(f"操作方式: {'移动文件' if move_files else '复制文件'}")
    print("=" * 60)
    
    return directory, mode, params, include_subdirs, exclude_extensions, move_files

if __name__ == "__main__":
    # 获取用户输入
    directory, mode, params, include_subdirs, exclude_extensions, move_files = get_user_input()
    
    # 生成并显示预览
    classify_plan = generate_classify_plan(
        directory=directory,
        mode=mode,
        params=params,
        include_subdirs=include_subdirs,
        exclude_extensions=exclude_extensions
    )
    
    # 如果有文件需要分类，询问是否执行
    if show_classify_preview(classify_plan):
        confirm = input("\n确认执行文件分类？(y/n): ").strip().lower()
        if confirm == 'y':
            execute_classify(classify_plan, move_files=move_files)
        else:
            print("操作已取消")

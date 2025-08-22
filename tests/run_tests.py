#!/usr/bin/env python3
"""
测试运行器脚本，用于运行所有单元测试
"""
import unittest
import argparse
import os
import sys
from unittest import TestLoader, TextTestRunner
from coverage import Coverage

def run_tests(verbose=1, cover=False):
    """运行所有单元测试

    Args:
        verbose: 详细程度 (0-2)
        cover: 是否生成覆盖率报告

    Returns:
        bool: 测试是否全部通过
    """
    # 设置测试目录
    test_dir = os.path.dirname(os.path.abspath(__file__))
    project_dir = os.path.dirname(test_dir)

    # 将项目根目录添加到Python路径
    if project_dir not in sys.path:
        sys.path.append(project_dir)

    # 如果启用覆盖率测试
    if cover:
        cov = Coverage(source=['src'])
        cov.start()

    # 加载所有测试用例
    test_loader = TestLoader()
    test_suite = test_loader.discover(test_dir, pattern='test_*.py')

    # 运行测试
    test_runner = TextTestRunner(verbosity=verbose)
    result = test_runner.run(test_suite)

    # 生成覆盖率报告
    if cover:
        cov.stop()
        cov.save()
        print('\n覆盖率报告:')
        cov.report()
        # 可选：生成HTML报告
        cov.html_report(directory=os.path.join(test_dir, 'coverage_html'))
        print(f'HTML覆盖率报告已保存至: {os.path.join(test_dir, "coverage_html")}')

    return result.wasSuccessful()

if __name__ == '__main__':
    # 解析命令行参数
    parser = argparse.ArgumentParser(description='运行项目单元测试')
    parser.add_argument('-v', '--verbose', type=int, choices=[0, 1, 2], default=1,
                        help='测试输出详细程度 (0-2)')
    parser.add_argument('-c', '--coverage', action='store_true',
                        help='生成测试覆盖率报告')
    args = parser.parse_args()

    # 运行测试
    success = run_tests(verbose=args.verbose, cover=args.coverage)

    # 根据测试结果设置退出码
    sys.exit(0 if success else 1)
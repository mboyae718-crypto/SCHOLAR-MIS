/**
* Template Name: Mentor
* Template URL: https://bootstrapmade.com/mentor-free-education-bootstrap-theme/
* Updated: Jul 07 2025 with Bootstrap v5.3.7
* Author: BootstrapMade.com
* License: https://bootstrapmade.com/license/
*/

(function() {
  "use strict";

  /**
   * Course details and enrollment
   */
  const courseModal = document.querySelector('#courseEnrollmentModal');

  if (courseModal) {
    const courseTitle = courseModal.querySelector('#courseEnrollmentTitle');
    const courseLevel = courseModal.querySelector('#courseModalLevel');
    const courseCategory = courseModal.querySelector('#courseModalCategory');
    const coursePrice = courseModal.querySelector('#courseModalPrice');
    const courseDescription = courseModal.querySelector('#courseModalDescription');
    const courseSponsor = courseModal.querySelector('#courseModalSponsor');
    const courseModules = courseModal.querySelector('#courseModalModules');
    const courseNameInput = courseModal.querySelector('[name="course_name"]');

    function showCourseDetails(courseItem) {
      const title = courseItem.querySelector('h3').textContent.trim();
      const sponsor = courseItem.querySelector('.course-sponsor');
      courseTitle.textContent = title;
      courseLevel.textContent = courseItem.closest('.course-group').querySelector('.course-group-heading h2').textContent.trim();
      courseCategory.textContent = courseItem.querySelector('.category').textContent.trim();
      coursePrice.textContent = courseItem.querySelector('.price').textContent.trim();
      courseDescription.textContent = courseItem.querySelector('.description').textContent.trim();
      courseSponsor.textContent = sponsor ? sponsor.textContent.trim() : '';
      courseSponsor.classList.toggle('d-none', !sponsor);
      courseModules.textContent = '';
      courseItem.querySelectorAll('.course-modules li').forEach((module) => {
        const moduleItem = document.createElement('li');
        moduleItem.textContent = module.textContent.trim();
        courseModules.appendChild(moduleItem);
      });
      courseNameInput.value = title;
      bootstrap.Modal.getOrCreateInstance(courseModal).show();
    }

    document.querySelectorAll('.courses .course-item h3 a').forEach((courseLink) => {
      courseLink.addEventListener('click', (event) => {
        event.preventDefault();
        showCourseDetails(courseLink.closest('.course-item'));
      });
    });

    if (courseModal.dataset.open === 'true') {
      const requestedCourse = courseNameInput.value;
      const matchingCourse = Array.from(document.querySelectorAll('.courses .course-item')).find((courseItem) =>
        courseItem.querySelector('h3').textContent.trim() === requestedCourse
      );

      if (matchingCourse) {
        showCourseDetails(matchingCourse);
      } else {
        courseTitle.textContent = requestedCourse;
        bootstrap.Modal.getOrCreateInstance(courseModal).show();
      }
    }
  }

  /**
   * Apply .scrolled class to the body as the page is scrolled down
   */
  function toggleScrolled() {
    const selectBody = document.querySelector('body');
    const selectHeader = document.querySelector('#header');
    if (!selectHeader.classList.contains('scroll-up-sticky') && !selectHeader.classList.contains('sticky-top') && !selectHeader.classList.contains('fixed-top')) return;
    window.scrollY > 100 ? selectBody.classList.add('scrolled') : selectBody.classList.remove('scrolled');
  }

  document.addEventListener('scroll', toggleScrolled);
  window.addEventListener('load', toggleScrolled);

  /**
   * Mobile nav toggle
   */
  const mobileNavToggleBtn = document.querySelector('.mobile-nav-toggle');

  function mobileNavToogle() {
    document.querySelector('body').classList.toggle('mobile-nav-active');
    mobileNavToggleBtn.classList.toggle('bi-list');
    mobileNavToggleBtn.classList.toggle('bi-x');
  }
  if (mobileNavToggleBtn) {
    mobileNavToggleBtn.addEventListener('click', mobileNavToogle);
  }

  /**
   * Hide mobile nav on same-page/hash links
   */
  document.querySelectorAll('#navmenu a').forEach(navmenu => {
    navmenu.addEventListener('click', () => {
      if (document.querySelector('.mobile-nav-active')) {
        mobileNavToogle();
      }
    });

  });

  /**
   * Toggle mobile nav dropdowns
   */
  document.querySelectorAll('.navmenu .toggle-dropdown').forEach(navmenu => {
    navmenu.addEventListener('click', function(e) {
      e.preventDefault();
      this.parentNode.classList.toggle('active');
      this.parentNode.nextElementSibling.classList.toggle('dropdown-active');
      e.stopImmediatePropagation();
    });
  });

  /**
   * Preloader
   */
  const preloader = document.querySelector('#preloader');
  if (preloader) {
    window.addEventListener('load', () => {
      preloader.remove();
    });
  }

  /**
   * Scroll top button
   */
  let scrollTop = document.querySelector('.scroll-top');

  function toggleScrollTop() {
    if (scrollTop) {
      window.scrollY > 100 ? scrollTop.classList.add('active') : scrollTop.classList.remove('active');
    }
  }
  scrollTop.addEventListener('click', (e) => {
    e.preventDefault();
    window.scrollTo({
      top: 0,
      behavior: 'smooth'
    });
  });

  window.addEventListener('load', toggleScrollTop);
  document.addEventListener('scroll', toggleScrollTop);

  /**
   * Animation on scroll function and init
   */
  function aosInit() {
    AOS.init({
      duration: 600,
      easing: 'ease-in-out',
      once: true,
      mirror: false
    });
  }
  window.addEventListener('load', aosInit);

  /**
   * Initiate glightbox
   */
  const glightbox = GLightbox({
    selector: '.glightbox'
  });

  /**
   * Initiate Pure Counter
   */
  new PureCounter();

  /**
   * Init swiper sliders
   */
  function initSwiper() {
    document.querySelectorAll(".init-swiper").forEach(function(swiperElement) {
      let config = JSON.parse(
        swiperElement.querySelector(".swiper-config").innerHTML.trim()
      );

      if (swiperElement.classList.contains("swiper-tab")) {
        initSwiperWithCustomPagination(swiperElement, config);
      } else {
        new Swiper(swiperElement, config);
      }
    });
  }

  window.addEventListener("load", initSwiper);

})();